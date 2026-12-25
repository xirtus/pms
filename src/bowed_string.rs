//! Bowed, plucked and struck string: a two-segment travelling-wave model with a
//! hysteretic stick-slip junction (McIntyre, Schumacher & Woodhouse 1983), a
//! torsional admittance at the bow and per-period string losses, at 2x oversampling.

use crate::dsp::{midi_to_hz, Allpass1, Biquad, Decimator2x, DelayLine, OnePole, PinkNoise, Rng, TWO_PI};
use crate::exciter_ssm::{ExciterSsm16, ExciterSsmWeights16, IN_DIM as SSM_IN_DIM};
use crate::non_note::{NonNoteEngine, NonNoteProfile};
use crate::player_state::{ExpressionMode, PlayerFrame, PlayerState};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum InstrumentKind {
    Violin,
    Viola,
    Cello,
    Bass,
}

impl InstrumentKind {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "viola" => Self::Viola,
            "cello" => Self::Cello,
            "bass" | "double_bass" | "double-bass" | "contrabass" => Self::Bass,
            _ => Self::Violin,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Violin => "violin",
            Self::Viola => "viola",
            Self::Cello => "cello",
            Self::Bass => "bass",
        }
    }

    /// Open string MIDI notes (lowest to highest).
    pub fn open_midi(self) -> [f64; 4] {
        match self {
            Self::Violin => [55.0, 62.0, 69.0, 76.0], // G3, D4, A4, E5
            Self::Viola => [48.0, 55.0, 62.0, 69.0],  // C3, G3, D4, A4
            Self::Cello => [36.0, 43.0, 50.0, 57.0],  // C2, G2, D3, A3
            Self::Bass => [28.0, 33.0, 38.0, 43.0],   // E1, A1, D2, G2
        }
    }

    pub fn body_scale(self) -> f64 {
        match self {
            Self::Violin => 1.00,
            Self::Viola => 0.84,
            Self::Cello => 0.38,
            Self::Bass => 0.24,
        }
    }

    pub fn air_hp_hz(self) -> f64 {
        match self {
            // Fitted against 0-click 9-note REF Solo Strings captures
            Self::Violin => 285.0,
            Self::Viola => 195.0,
            // Wave 9A: lowered below open C2 (65.41 Hz) so cello C-string blooms naturally.
            Self::Cello => 42.0,
            Self::Bass => 28.0,
        }
    }

    /// Wave impedance of the four strings relative to the top string.
    pub fn string_impedance(self) -> [f64; 4] {
        let db: [f64; 4] = match self {
            Self::Violin => [4.9, 3.2, 2.0, 0.0],
            Self::Viola => [5.5, 3.5, 2.0, 0.0],
            Self::Cello => [5.5, 3.5, 2.0, 0.0],
            Self::Bass => [5.5, 3.5, 2.0, 0.0],
        };
        db.map(|x| 10f64.powf(x / 20.0))
    }

    /// Per-string physical gauge / winding / bridge-coupling parameters:
    /// `(tors_rho, lp_harm_mul, kc_mul, disp_mul, y_vert_mul)`.
    /// Differentiates violin G3..E5 and cello C2 (tungsten-wound), G2 (silver/tungsten),
    /// D3 (alloy core), and A3 (steel-core singing top).
    pub fn string_gauge_physics(self, string: usize) -> (f64, f64, f64, f64, f64) {
        let idx = string.min(3);
        match self {
            Self::Violin => match idx {
                0 => (0.50, 0.80, 0.90, 1.35, 1.18), // G3: silver-wound warm low, bass-bar pumping
                1 => (0.44, 0.92, 0.96, 1.15, 1.08), // D4: aluminum-wound
                2 => (0.38, 1.00, 1.00, 0.95, 0.94), // A4: warm synthetic/core
                _ => (0.28, 0.48, 0.62, 0.78, 0.84), // E5: plain steel singing top with tamed HF glare
            },
            Self::Cello => match idx {
                0 => (0.54, 1.55, 1.05, 1.45, 1.22), // C2: heavy tungsten-wound, rich dispersion & bass-bar pumping
                1 => (0.48, 1.65, 1.08, 1.22, 1.12), // G2: tungsten/silver-wound warm low-mid
                2 => (0.42, 1.45, 1.00, 1.00, 0.98), // D3: chrome/alloy-wound core, smooth Helmholtz upper partials
                _ => (0.32, 1.25, 0.92, 0.85, 0.88), // A3: steel-core singing top with warm cello bridge hill
            },
            _ => (TORSION, 1.0, 1.0, 1.0, 1.0),
        }
    }

    /// Intonation habit of the reference players: the low strings sit a few cents
    /// high and the upper positions a few cents low (the flattening of a heavily
    /// bowed short string), within +-3.5 cents.
    pub fn intonation_cents(self, note: f64) -> f64 {
        let (c, mid, w) = match self {
            Self::Violin | Self::Cello => return 0.0,
            Self::Viola => (3.0, 58.0, 6.0),
            Self::Bass => (3.5, 48.0, 8.0),
        };
        -c * ((note - mid) / w).tanh()
    }

    /// Main air/wood resonance that can wolf against the string.
    /// Cello uses Zhang & Woodhouse (2014) JASA Table II measured player-held mobility (175.1 Hz).
    pub fn wolf_hz(self) -> f64 {
        match self {
            Self::Violin => 466.0,
            Self::Viola => 311.0,
            Self::Cello => 175.1,
            Self::Bass => 98.0,
        }
    }

    /// Quality factor of the wolf body resonance.
    /// Cello uses Zhang & Woodhouse (2014) JASA Table II measured player-held mobility (Q = 13.4).
    pub fn wolf_q(self) -> f64 {
        match self {
            Self::Cello => 13.4,
            _ => 22.0,
        }
    }

    pub fn default_section_players(self) -> usize {
        match self {
            Self::Violin => 8,
            Self::Viola => 6,
            Self::Cello => 5,
            Self::Bass => 4,
        }
    }

    /// (loop_fc_scale, attack_time_scale, rosin_bp_hz)
    pub fn string_family_physics(self) -> (f64, f64, f64) {
        match self {
            Self::Violin => (1.00, 1.00, 2400.0),
            Self::Viola => (0.86, 1.15, 1950.0),
            Self::Cello => (0.60, 1.45, 1350.0),
            Self::Bass => (0.44, 1.75, 950.0),
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Articulation {
    Arco,
    Spiccato,
    Pizzicato,
    /// Struck with the wood of the bow.
    ColLegno,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BowLift {
    /// Bow lifts off the string on note-off: string rings freely into the body/hall.
    OffString,
    /// Bow stays resting on the string on note-off: crisp damped stop.
    OnString,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HarmonicsMode {
    Off,
    /// Light finger at 1/2 of the string: octave flageolet.
    Octave,
    /// Light finger at 1/3: octave + fifth.
    Twelfth,
    /// Light finger at 1/4: double octave.
    DoubleOctave,
}

impl HarmonicsMode {
    pub fn multiple(self) -> f64 {
        match self {
            Self::Off => 1.0,
            Self::Octave => 2.0,
            Self::Twelfth => 3.0,
            Self::DoubleOctave => 4.0,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MicroTuningPreset {
    Equal,
    JustMajor,
    Pythagorean,
    MaqamRast,
    MaqamBayati,
    MaqamHijaz,
}

impl MicroTuningPreset {
    /// Returns 12-note per-pitch-class cent offsets (C=0 .. B=11).
    pub fn cents(self) -> [f64; 12] {
        match self {
            Self::Equal => [0.0; 12],
            Self::JustMajor => [0.0, -29.3, 3.9, 15.6, -13.7, -2.0, -9.8, 2.0, 13.7, -15.6, 17.6, -11.7],
            Self::Pythagorean => [0.0, -9.8, 3.9, -5.9, 7.8, -2.0, 11.7, 2.0, -7.8, 5.9, -3.9, 9.8],
            // Rast on C: E and B half-flat.
            Self::MaqamRast => [0.0, 0.0, 0.0, 0.0, -50.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -50.0],
            // Bayati on D (D E-half-flat F G A Bb C): only the second degree moves.
            Self::MaqamBayati => [0.0, 0.0, 0.0, 0.0, -50.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            // Augmented second flavor (Db slightly low, F# slightly high)
            Self::MaqamHijaz => [0.0, -12.0, 0.0, 0.0, -14.0, 0.0, 0.0, 0.0, -12.0, 0.0, 0.0, -14.0],
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub struct ViolinParams {
    /// Expression / bow speed [0.0..1.0]
    pub expression: f64,
    /// Bow normal force [0.0..1.0]; 0.5 rides the middle of the Schelleng wedge.
    pub bow_pressure: f64,
    /// Bow position as a fraction of the sounding length from the bridge
    /// (~0.04 sul ponticello, ~0.11 ordinario, ~0.22 sul tasto)
    pub bow_position: f64,
    /// String brightness [0.0..1.0]: how far up the harmonics the Helmholtz corner stays sharp.
    pub brightness: f64,
    /// Low-mid body fullness [0.0..1.0]
    pub fullness: f64,
    /// Vibrato rate in Hz
    pub vibrato_rate: f64,
    /// Vibrato depth in cents (0..50)
    pub vibrato_depth: f64,
    /// Seconds for the vibrato to open up after a note starts.
    pub vibrato_onset: f64,
    /// Tremolo (rapid bow reversals) depth [0.0..1.0]
    pub tremolo_depth: f64,
    /// Tremolo rate in Hz
    pub tremolo_rate: f64,
    /// Portamento / legato glide time in ms
    pub portamento_ms: f64,
    /// Sordino: mass added to the bridge [0.0..1.0] (rubber mute .. heavy practice mute)
    pub sordino: f64,
    /// Rosin / bow-hair noise amount [0.0..1.0]
    pub bow_noise: f64,
    /// Unsteadiness of the bow arm: slow random speed, force and position [0.0..1.0]
    pub bow_unsteady: f64,
    /// Noise of the hair catching the string at onsets and bow changes [0.0..1.0]
    pub bow_catch: f64,
    /// Attack character [0.0..1.0]: 0 = slow and soft, 0.5 = reference, 1 = fast, biting consonant.
    pub attack: f64,
    /// How much key velocity above the expression level accents the start [0.0..1.0]
    pub accent: f64,
    /// Thrown bow [0.0..1.0]: 0 = on the string, 1 = the hair leaves after 60 ms (spiccato).
    pub bounce: f64,
    /// Left-hand finger firmness [0.0..1.0]: soft finger pads damp a stopped string.
    pub finger_damping: f64,
    /// Sympathetic open-string resonance mix [0.0..1.0]
    pub sympathetic: f64,
    /// Hall / stage ambience amount [0.0..1.0]
    pub ambience: f64,
    /// Room size [0.35..1.5]
    pub room_size: f64,
    /// 2D room stage: source azimuth angle [-1.0 left .. +1.0 right]
    pub source_angle: f64,
    /// 2D room stage: source distance [0.0 close .. 1.0 far]
    pub source_distance: f64,
    /// 2D room stage: stereo mic spread [0.0 mono .. 1.0 wide]
    pub mic_spread: f64,
    /// Divisi anti-phasing allpass decorrelation [0.0..1.0]
    pub divisi_anti_phase: f64,
    /// Manual bowing mode: continuous bow position `manual_bow_pos` drives bow velocity via dv/dt
    pub manual_bowing: bool,
    /// Continuous bow position [0.0..1.0] when `manual_bowing` is enabled
    pub manual_bow_pos: f64,
    /// Alternate fingering string shift (0 = auto, +1 = one string lower, higher position)
    pub alt_fingering: i8,
    /// Concert A reference pitch in Hz (440.0 standard, 432.0 supported)
    pub tuning_hz: f64,
    /// Live pitch bend in semitones (e.g. -2.0 .. +2.0)
    pub pitch_bend: f64,
    /// 12-note per-pitch-class microtuning offsets in cents (C=0 .. B=11)
    pub micro_tuning_cents: [f64; 12],
    /// Bow lift behavior on note-off (OffString vs OnString)
    pub bow_lift: BowLift,
    /// Natural/artificial harmonics mode
    pub harmonics: HarmonicsMode,
    /// Bypass modal body and output raw bridge force (for body-fitter calibration)
    pub raw_bridge: bool,
    /// Causal ExciterSSM-16 bridge-excitation micro-residual mix [0.0..1.0] (default 0.0 = pure physics)
    pub exciter_ssm: f64,
    /// Master output volume
    pub volume: f64,
    /// Articulation mode
    pub articulation: Articulation,
}

impl Default for ViolinParams {
    fn default() -> Self {
        Self {
            expression: 0.72,
            bow_pressure: 0.5,
            bow_position: 0.11,
            brightness: 0.5,
            fullness: 0.50,
            vibrato_rate: 5.5,
            vibrato_depth: 0.0,
            vibrato_onset: 0.12,
            tremolo_depth: 0.0,
            tremolo_rate: 12.2,
            portamento_ms: 45.0,
            sordino: 0.0,
            bow_noise: 0.5,
            bow_unsteady: 0.25,
            bow_catch: 0.5,
            attack: 0.5,
            accent: 0.5,
            bounce: 0.0,
            finger_damping: 0.5,
            sympathetic: 0.5,
            ambience: 0.50,
            room_size: 0.85,
            source_angle: 0.0,
            source_distance: 0.30,
            mic_spread: 0.70,
            divisi_anti_phase: 0.0,
            manual_bowing: false,
            manual_bow_pos: 0.5,
            alt_fingering: 0,
            tuning_hz: 440.0,
            pitch_bend: 0.0,
            micro_tuning_cents: [0.0; 12],
            bow_lift: BowLift::OffString,
            harmonics: HarmonicsMode::Off,
            raw_bridge: false,
            exciter_ssm: 0.0,
            volume: 1.0,
            articulation: Articulation::Arco,
        }
    }
}

/// Which of the four strings a note is stopped on (0 = lowest).
pub(crate) fn string_for(kind: InstrumentKind, midi_note: f64, alt_fingering: i8) -> usize {
    let open = kind.open_midi();
    let base = (0..4).rev().find(|&i| midi_note >= open[i] - 0.5).unwrap_or(0) as i32;
    (base - alt_fingering as i32).clamp(0, 3) as usize
}

/// What ageing does to one string and the bow hair that plays it (all zero when mint).
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct StringWear {
    /// Pegs that have slipped: cents, per string.
    pub detune: [f64; 4],
    /// False (unevenly worn) strings: 0..1 pitch instability and stiffness.
    pub falseness: f64,
    /// Dead strings: extra damping of the Helmholtz corner and ring, 0..1.
    pub dead: f64,
    /// Bald, unevenly rosined hair: grip lost in patches along the bow, 0..1.
    pub bald: f64,
    /// Rosin dust and loose hairs: slip noise, 0..1.
    pub hiss: f64,
    /// Wolf: how strongly the main body resonance moves the bridge under the string, 0..1.
    pub wolf: f64,
}

/// Per-instrument string, bow-arm and stage constants (fitted on the non-held-out
/// reference clips; see `Voicing` for the meaning and units of each column).
// VOICING-TABLE-BEGIN
const VOICINGS: [[f64; 14]; 8] = [
    [0.025, 0.06, 0.85, 3.4, 0.02, 14.0, 0.052, 3.0, 0.7, 2.6, 0.7, 0.25, 0.004, 0.0], // solo_violin
    [0.04, 0.03, 0.5, 2.5, 0.03, 14.0, 0.15, 1.0, 0.7, 2.2, 0.7, 0.35, 0.004, 1.0], // solo_viola
    [0.04, 0.04, 0.8, 3.0, 0.03, 9.5, 0.03, 0.3, 0.7, 1.25, 0.7, 0.35, 0.004, 0.0], // solo_cello
    [0.025, 0.07, 0.5, 4.0, 0.03, 14.0, 0.012, 0.3, 0.3, 1.25, 0.7, 0.35, 0.004, 8.0], // solo_bass
    [0.04, 0.07, 0.8, 2.5, 0.03, 14.0, 0.15, 0.0, 1.5, 2.2, 0.7, 0.2, 0.004, 0.0], // sec_violin
    [0.04, 0.07, 0.8, 3.4, 0.03, 14.0, 0.15, 0.0, 1.5, 2.2, 0.7, 0.35, 0.004, 0.0], // sec_viola
    [0.04, 0.07, 0.8, 3.0, 0.03, 14.0, 0.03, 0.3, 1.5, 1.25, 0.7, 0.7, 0.004, 0.0], // sec_cello
    [0.06, 0.07, 0.8, 4.0, 0.03, 14.0, 0.008, 0.3, 1.5, 2.2, 0.7, 0.6, 0.004, 0.0], // sec_bass
];
// VOICING-TABLE-END

#[derive(Clone, Copy)]
pub(crate) struct Voicing {
    /// Bow-speed attack time constant at the reference pitch, seconds.
    pub atk_tau: f64,
    /// Bow-speed decay after note-off, seconds.
    pub rel_tau: f64,
    /// Fraction of full speed at which the decelerating bow leaves the string.
    pub lift_at: f64,
    /// Free-decay rate: dB per second = `loss_r0` * sqrt(f0).
    pub loss_r0: f64,
    /// Extra loss of a finger-stopped string, dB per period.
    pub finger_db: f64,
    /// Harmonic number of the corner-rounding lowpass.
    pub corner: f64,
    /// Hair hiss level.
    pub noise: f64,
    /// Extra bow force before the string first lets go (onset "bite").
    pub bite: f64,
    /// Room: reverberant level, size, high-frequency damping, first reflections.
    pub room: f64,
    pub room_size: f64,
    pub room_damping: f64,
    pub early: f64,
    /// Bridge-to-open-strings coupling.
    pub symp: f64,
    /// dB taken out of the string by the hair as the bow comes to rest and leaves.
    pub hold: f64,
}

impl Voicing {
    pub fn of(kind: InstrumentKind, section: bool) -> Self {
        let row = VOICINGS[kind as usize + if section { 4 } else { 0 }];
        let v = |i: usize, _slot: usize| row[i];
        Self {
            atk_tau: v(0, 20),
            rel_tau: v(1, 21),
            lift_at: v(2, 22),
            loss_r0: v(3, 23),
            finger_db: v(4, 24),
            corner: v(5, 25),
            noise: v(6, 26),
            bite: v(7, 27),
            room: v(8, 30),
            room_size: v(9, 31),
            room_damping: v(10, 32),
            early: v(11, 33),
            symp: v(12, 34),
            hold: v(13, 35),
        }
    }
}

/// Slowly wandering random value in [-1, 1] (bow arm, intonation).
#[derive(Clone)]
struct Wander {
    rng: Rng,
    v: f64,
    target: f64,
    left: f64,
}

impl Wander {
    fn new(seed: u64) -> Self {
        Self { rng: Rng::new(seed), v: 0.0, target: 0.0, left: 0.0 }
    }
    #[inline]
    fn next(&mut self, dt: f64, hz: f64) -> f64 {
        self.left -= dt;
        if self.left <= 0.0 {
            self.target = self.rng.next_bipolar();
            self.left = (0.5 + self.rng.next_unipolar()) / hz;
        }
        self.v += (self.target - self.v) * (dt * hz * 3.0).min(1.0);
        self.v
    }
}

/// 4-pole fractional-diffusion (`s^{-1/2}`, Woodhouse 2003) Prony time constants (seconds)
/// spanning within-cycle slip-end flash heating (0.18 ms, 1.4 ms) to phrase-level thermal
/// rosin memory (11 ms, 75 ms).
const ROSIN_PRONY_TAU_S: [f64; 4] = [0.00018, 0.0014, 0.011, 0.075];
/// Exact normalized `s^{-1/2}` Prony weights (`w_k ∝ sqrt(tau_k)`, sum = 1.0) so the 4-pole
/// impulse response tracks Woodhouse (2003) `1/sqrt(t)` diffusion across `[0.18 ms, 75 ms]`
/// while preserving the Schelleng-calibrated equilibrium (`mu_s=0.80, mu_d=0.30`).
const ROSIN_PRONY_W: [f64; 4] = [0.0312, 0.0871, 0.2441, 0.6376];

/// Thermal rosin film temperature `T[n]` (Smith & Woodhouse 2000; Woodhouse 2003)
/// via a 4-pole fractional-diffusion `s^{-1/2}` Prony bank with hot-hair advection cooling,
/// coupled with semi-implicit elasto-plastic pre-sliding bristle state `z[n]`
/// (Dupont et al. 2002; Serafin 2004).
#[derive(Clone, Copy, Debug)]
pub struct ThermalElastoPlasticRosin {
    pub temp: f64,
    pub z: f64,
    pub e_cool: f64,
    pub e_cool_k: [f64; 4],
    pub temp_modes: [f64; 4],
    pub dt_os: f64,
    pub r_th: f64,
    pub t_amb: f64,
    pub t_g: f64,
    pub dt_g: f64,
    pub mu_0: f64,
    pub mu_min: f64,
    pub mu_s: f64,
    pub v_s: f64,
    pub sigma_0: f64,
    pub sigma_1: f64,
    pub sigma_2: f64,
    pub theta_ba: f64,
}

impl ThermalElastoPlasticRosin {
    pub fn new(fs_os: f64) -> Self {
        let fs = fs_os.max(1000.0);
        let e_cool_k = ROSIN_PRONY_TAU_S.map(|tau| (-1.0 / (tau * fs)).exp());
        Self {
            temp: 22.0,
            z: 0.0,
            e_cool: (-1.0 / (0.0025 * fs)).exp(),
            e_cool_k,
            temp_modes: [0.0; 4],
            dt_os: 1.0 / fs,
            r_th: 240.0,
            t_amb: 22.0,
            t_g: 55.0,
            dt_g: 8.0,
            mu_0: 0.34,
            mu_min: 0.25,
            mu_s: 0.80,
            v_s: 0.05,
            sigma_0: 55_000.0,
            sigma_1: 0.15,
            sigma_2: 0.015,
            theta_ba: 0.65,
        }
    }

    #[inline]
    pub fn reset(&mut self) {
        self.temp = self.t_amb;
        self.temp_modes = [0.0; 4];
        self.z = 0.0;
    }

    /// Instantaneous rosin film sliding friction coefficient `mu_th(T)` across
    /// the glass transition `t_g` (~55 C).
    #[inline]
    pub fn mu_thermal(&self) -> f64 {
        let x = ((self.temp - self.t_g) / self.dt_g.max(1e-3)).clamp(-30.0, 30.0);
        self.mu_min + (self.mu_0 - self.mu_min) / (1.0 + x.exp())
    }

    /// Update the 4-pole `s^{-1/2}` Prony thermal diffusion bank with interface slip power
    /// `p_fric` and hot-hair advection cooling rate `adv_rate` (1/s = hair-partition * |v_b|/w_ribbon).
    #[inline]
    fn update_thermal_prony(&mut self, p_fric: f64, adv_rate: f64) {
        let adv_cool = 1.0 / (1.0 + self.dt_os * adv_rate.max(0.0));
        // Gentle equilibrium calibration (+10%) offsets mean advection loss at nominal mf speed
        // so steady-state thermal softening stays anchored to the Schelleng equilibrium.
        let heat_eq = self.r_th * p_fric * if adv_rate > 0.0 { 1.10 } else { 1.0 };
        let mut dt_sum = 0.0;
        for k in 0..4 {
            let ek = self.e_cool_k[k];
            let m = (ek * adv_cool * self.temp_modes[k]
                + (1.0 - ek) * (ROSIN_PRONY_W[k] * heat_eq))
                .max(0.0);
            self.temp_modes[k] = m;
            dt_sum += m;
        }
        self.temp = (self.t_amb + dt_sum).clamp(self.t_amb, 140.0);
    }

    /// Standalone semi-implicit elasto-plastic + thermal rosin update for a given
    /// relative slip velocity `v_slip` and normal force `f_b`.
    #[inline]
    pub fn step(&mut self, dt: f64, v_slip: f64, f_b: f64) -> f64 {
        let mu_th = self.mu_thermal();
        let vs = self.v_s.max(1e-5);
        let mu_ss = mu_th + (self.mu_s - mu_th) * (-(v_slip / vs).powi(2)).exp();
        let z_ss_mag = (f_b * mu_ss / self.sigma_0.max(1.0)).max(1e-12);
        let z_ba = self.theta_ba * z_ss_mag;
        let z_abs = self.z.abs();
        let alpha = if v_slip * self.z <= 0.0 || z_abs <= z_ba {
            0.0
        } else if z_abs >= z_ss_mag {
            1.0
        } else {
            0.5 * (1.0 - (std::f64::consts::PI * (z_abs - z_ba) / (z_ss_mag - z_ba).max(1e-12)).cos())
        };
        let z_next = ((self.z + dt * v_slip) / (1.0 + dt * alpha * (v_slip.abs() / z_ss_mag)))
            .clamp(-1.05 * z_ss_mag, 1.05 * z_ss_mag);
        let z_dot = (z_next - self.z) / dt.max(1e-12);
        self.z = z_next;
        let f_fric = self.sigma_0 * z_next + self.sigma_1 * z_dot + self.sigma_2 * v_slip;
        self.update_thermal_prony((f_fric * v_slip).abs(), 0.0);
        f_fric
    }

    /// Unconditionally passive wave-coupled elasto-plastic bristle + 4-pole Prony thermal
    /// rosin film step. Tracks the exact torsion-coupled equilibrium force
    /// `f_target` (so sticking locks cleanly to `d / g` with zero drift or
    /// torsional overshoot), combines stiff elastic pre-sliding (`alpha = 0`
    /// below breakaway `z_ba`) with smooth plastic corner softening, and heats
    /// `temp_modes[0..4]` from true interface slip power `|f * (d - g * f)|` with
    /// velocity-dependent hot-hair advection cooling (`adv_rate`).
    #[inline]
    fn step_wave_coupled(
        &mut self,
        d: f64,
        g: f64,
        f_b: f64,
        f_target: f64,
        a_soft: f64,
        sticking: bool,
        adv_rate: f64,
    ) -> f64 {
        let sigma_0 = self.sigma_0.max(1.0);
        let z_target = f_target / sigma_0;
        let z_ss_mag = (f_b * self.mu_s / sigma_0).max(1e-12);
        let z_ba = self.theta_ba * z_ss_mag;
        let z_abs = self.z.abs();
        let dz = z_target - self.z;
        let alpha = if dz * self.z <= 0.0 || z_abs <= z_ba {
            0.0
        } else if z_abs >= z_ss_mag {
            1.0
        } else {
            0.5 * (1.0 - (std::f64::consts::PI * (z_abs - z_ba) / (z_ss_mag - z_ba).max(1e-12)).cos())
        };

        let a_base = a_soft.clamp(0.01, 0.95);
        let a_eff = if sticking {
            (a_base * (1.0 + 0.25 * (1.0 - alpha))).clamp(0.01, 0.95)
        } else {
            a_base
        };

        let z_next = self.z + a_eff * dz;
        self.z = z_next;
        let f_ep = sigma_0 * z_next;
        // True bow-string surface slip velocity accounting for torsional admittance `g`.
        let v_slip_act = d - g * f_ep;
        let p_fric = if sticking {
            (f_ep * v_slip_act).abs() * 0.25
        } else {
            (f_ep * v_slip_act).abs()
        };

        self.update_thermal_prony(p_fric, adv_rate);
        f_ep
    }

    /// Relax bristle micro-strain and cool all 4 Prony thermal poles toward ambient when lifted.
    #[inline]
    fn cool_idle(&mut self) {
        self.z *= self.e_cool;
        let mut dt_sum = 0.0;
        for k in 0..4 {
            self.temp_modes[k] *= self.e_cool_k[k];
            dt_sum += self.temp_modes[k];
        }
        self.temp = (self.t_amb + dt_sum).clamp(self.t_amb, 140.0);
    }
}

/// Analytic 2x2 dual-polarization bridge admittance scatterer (Mansour, Woodhouse & Scavone 2016).
/// Couples horizontal (bowing plane) and vertical (top-plate normal) velocity waves
/// `v_plus = [v_y^+, v_z^+]` through instantaneous bridge admittance `y0` and modal velocity
/// history `v_hist`, returning `(v_minus, f_bridge)` in 6 FLOPs for the 2x2 inverse.
#[inline]
pub fn bridge_scatter_2x2(
    v_plus: [f64; 2],
    v_hist: [f64; 2],
    y0: [[f64; 2]; 2],
    zs: [f64; 2],
) -> ([f64; 2], [f64; 2]) {
    let a00 = y0[0][0] * zs[0];
    let a01 = y0[0][1] * zs[1];
    let a10 = y0[1][0] * zs[0];
    let a11 = y0[1][1] * zs[1];
    let r0 = (a00 - 1.0) * v_plus[0] + a01 * v_plus[1] + v_hist[0];
    let r1 = a10 * v_plus[0] + (a11 - 1.0) * v_plus[1] + v_hist[1];
    let (m00, m01, m10, m11) = (1.0 + a00, a01, a10, 1.0 + a11);
    let det = m00 * m11 - m01 * m10;
    let inv_det = if det.abs() > 1e-15 { 1.0 / det } else { 0.0 };
    let v_minus = [(m11 * r0 - m01 * r1) * inv_det, (-m10 * r0 + m00 * r1) * inv_det];
    let f_bridge = [zs[0] * (v_plus[0] - v_minus[0]), zs[1] * (v_plus[1] - v_minus[1])];
    (v_minus, f_bridge)
}

const RIBBON_LEN: usize = 32;
const RIBBON_MASK: usize = RIBBON_LEN - 1;
const RIBBON_TAPS: usize = 5;
/// Matched 5-tap causal lateral-compliance bow-ribbon spatial weights
/// (outer edge -> inner flank -> taut center core -> inner flank -> outer edge).
const RIBBON_WEIGHTS: [f64; RIBBON_TAPS] = [0.04, 0.14, 0.64, 0.14, 0.04];
/// Zero-heap-alloc stack ring buffer for 3rd-polarization longitudinal waveguide (`c_L ~ 10.5 * c_T`).
const LONG_LEN: usize = 512;
const LONG_MASK: usize = LONG_LEN - 1;
/// Subtle passive longitudinal-to-bridge coupling gain (ff quadratic phantom partials).
const LONG_COUPLE_GAIN: f64 = 0.035;
const EXCITER_SSM_BRIDGE_NORM: f64 = 2.0;
const EXCITER_SSM_F_REF: f64 = 440.0;

/// Zero-heap-allocation causal 8-channel physical conditioning frontend for
/// [`ExciterSsm16`] matching `tools/diff_fit/train_violin_ssm.py`.
#[derive(Clone)]
struct ExciterSsmFrontend {
    a_bore: f64,
    b_bore: f64,
    dp_scale: f64,
    a_env: f64,
    a_fast: f64,
    a_slow: f64,
    a_age: f64,
    a_br: f64,
    p_bore: f64,
    u_prev: f64,
    env_sq: f64,
    fast_sq: f64,
    slow_sq: f64,
    age_sat: f64,
    hf_sq: f64,
    lf_sq: f64,
}

impl ExciterSsmFrontend {
    fn new(fs_out: f64) -> Self {
        let fs = fs_out.max(8_000.0);
        let a_bore = (-TWO_PI * EXCITER_SSM_F_REF / fs).exp();
        Self {
            a_bore,
            b_bore: (1.0 - a_bore) * std::f64::consts::SQRT_2,
            dp_scale: fs / (TWO_PI * EXCITER_SSM_F_REF),
            a_env: (-1.0 / (0.010 * fs)).exp(),
            a_fast: (-1.0 / (0.003 * fs)).exp(),
            a_slow: (-1.0 / (0.035 * fs)).exp(),
            a_age: (-1.0 / (0.060 * fs)).exp(),
            a_br: (-1.0 / (0.015 * fs)).exp(),
            p_bore: 0.0,
            u_prev: 0.0,
            env_sq: 0.0,
            fast_sq: 0.0,
            slow_sq: 0.0,
            age_sat: 0.0,
            hf_sq: 0.0,
            lf_sq: 0.0,
        }
    }

    #[inline]
    fn reset(&mut self) {
        self.p_bore = 0.0;
        self.u_prev = 0.0;
        self.env_sq = 0.0;
        self.fast_sq = 0.0;
        self.slow_sq = 0.0;
        self.age_sat = 0.0;
        self.hf_sq = 0.0;
        self.lf_sq = 0.0;
    }

    #[inline]
    fn step(&mut self, u_bridge: f64, f0_hz: f64) -> [f64; SSM_IN_DIM] {
        let u_s = if u_bridge.is_finite() { u_bridge * EXCITER_SSM_BRIDGE_NORM } else { 0.0 };
        self.p_bore = self.a_bore * self.p_bore + self.b_bore * u_s;
        let dp_mouth = (u_s - self.u_prev) * self.dp_scale;
        self.u_prev = u_s;
        let f0_norm = (f0_hz.clamp(80.0, 4000.0) / EXCITER_SSM_F_REF).log2();
        let y2 = u_s * u_s;
        self.env_sq = self.a_env * self.env_sq + (1.0 - self.a_env) * y2;
        let env_rms = self.env_sq.max(0.0).sqrt();
        let env = env_rms * 4.0;
        self.fast_sq = self.a_fast * self.fast_sq + (1.0 - self.a_fast) * y2;
        self.slow_sq = self.a_slow * self.slow_sq + (1.0 - self.a_slow) * y2;
        let d_env = (self.fast_sq.max(0.0).sqrt() - self.slow_sq.max(0.0).sqrt()) * 12.0;
        let active = if env_rms > 1.5e-3 { 1.0 } else { 0.0 };
        self.age_sat = self.a_age * self.age_sat + (1.0 - self.a_age) * active;
        self.hf_sq = self.a_br * self.hf_sq + (1.0 - self.a_br) * (dp_mouth * dp_mouth);
        self.lf_sq = self.a_br * self.lf_sq + (1.0 - self.a_br) * y2;
        let bright_ctrl = (self.hf_sq.max(0.0).sqrt() / (self.lf_sq.max(0.0).sqrt() + 1.0e-3))
            .clamp(0.0, 4.0)
            * 0.25;
        [u_s, self.p_bore, dp_mouth, f0_norm, env, d_env, self.age_sat, bright_ctrl]
    }
}

/// 4-point cubic Lagrange fractional-delay read from a 32-sample stack ring buffer (`d >= 1.0`).
/// Preserves high-frequency Helmholtz partials inside the feedback loop without linear-interpolation loss.
#[inline]
fn read_ribbon(buf: &[f64; RIBBON_LEN], pos: usize, d: f64) -> f64 {
    let d = d.clamp(1.0, (RIBBON_LEN - 4) as f64);
    let di = d.floor() as usize;
    let frac = d - di as f64;
    let i1 = pos.wrapping_sub(di) & RIBBON_MASK;
    let i0 = (i1 + 1) & RIBBON_MASK;
    let i2 = i1.wrapping_sub(1) & RIBBON_MASK;
    let i3 = i1.wrapping_sub(2) & RIBBON_MASK;
    let y0 = buf[i0];
    let y1 = buf[i1];
    let y2 = buf[i2];
    let y3 = buf[i3];
    let c0 = y1;
    let c1 = y2 - (1.0 / 3.0) * y0 - 0.5 * y1 - (1.0 / 6.0) * y3;
    let c2 = 0.5 * (y0 + y2) - y1;
    let c3 = (1.0 / 6.0) * (y3 - y0) + 0.5 * (y1 - y2);
    ((c3 * frac + c2) * frac + c1) * frac + c0
}

/// 4-point cubic Lagrange fractional-delay read from the 512-sample longitudinal ring buffer.
#[inline]
fn read_long(buf: &[f64; LONG_LEN], pos: usize, d: f64) -> f64 {
    let d = d.clamp(2.0, (LONG_LEN - 4) as f64);
    let di = d.floor() as usize;
    let frac = d - di as f64;
    let i1 = pos.wrapping_sub(di) & LONG_MASK;
    let i0 = (i1 + 1) & LONG_MASK;
    let i2 = i1.wrapping_sub(1) & LONG_MASK;
    let i3 = i1.wrapping_sub(2) & LONG_MASK;
    let y0 = buf[i0];
    let y1 = buf[i1];
    let y2 = buf[i2];
    let y3 = buf[i3];
    let c0 = y1;
    let c1 = y2 - (1.0 / 3.0) * y0 - 0.5 * y1 - (1.0 / 6.0) * y3;
    let c2 = 0.5 * (y0 + y2) - y1;
    let c3 = (1.0 / 6.0) * (y3 - y0) + 0.5 * (y1 - y2);
    ((c3 * frac + c2) * frac + c1) * frac + c0
}

/// One string running at 2x oversampling.
///
/// Two travelling-wave segments (bow-bridge, bow-nut) meet at a 3-tap finite
/// bow-ribbon thermal elasto-plastic stick-slip junction, coupled at the bridge
/// to an orthogonal vertical string polarization via a 2x2 admittance matrix.
pub struct BowedString {
    kind: InstrumentKind,
    section: bool,
    voicing: Voicing,
    fs_os: f64,

    delay_b: DelayLine, // bow -> bridge -> bow (horizontal)
    delay_n: DelayLine, // bow -> nut/finger -> bow (horizontal)
    delay_v: DelayLine, // bridge -> nut -> bridge (orthogonal vertical polarization)
    lp_bridge: OnePole,
    lp_v: OnePole,
    disp_nut: Allpass1,
    disp_nut2: Allpass1,
    disp_v: Allpass1,
    disp_v2: Allpass1,
    wolf: Biquad,
    // Coupled 2-axis bridge-foot rocking vs compression hill resonators (~2.5-4.1 kHz)
    bridge_rock_lo: Biquad,
    bridge_island_hi: Biquad,
    rock_tilt_s: f64,

    // 5-tap finite bow-ribbon spatial averaging & matched writeback ring buffers
    vb_ribbon: [f64; RIBBON_LEN],
    vn_ribbon: [f64; RIBBON_LEN],
    f_ribbon: [f64; RIBBON_LEN],
    ribbon_pos: usize,
    ribbon_w: f64,
    ribbon_w_cur: f64,
    rosin: ThermalElastoPlasticRosin,
    tap_sticking: bool,
    tap_slip_sign: f64,
    tap_d_prev: f64,
    bridge_y0: [[f64; 2]; 2],
    vert_energy: f64,

    // 3rd polarization: zero-heap-alloc Kirchhoff-Carrier longitudinal waveguide (c_L ~ 10.5 * c_T)
    // driven quadratically by instantaneous transverse slope energy E_slope ~ v_y^2 + v_z^2
    // with strictly energy-passive SAV/bounded gain.
    delay_l: [f64; LONG_LEN],
    long_pos: usize,
    dl_t: f64,
    dl: f64,
    g_l: f64,
    lp_l: OnePole,
    long_dc: f64,
    long_dc_a: f64,
    long_energy: f64,

    noise: PinkNoise,
    hiss_rng: Rng,
    hiss_lp: OnePole,
    hiss_lp2: OnePole,
    hiss_hp: Biquad,
    noise_lp: OnePole,
    friction_hp: Biquad,
    tick_lp: OnePole,
    preslip_hp: Biquad,
    preslip_lp: Biquad,
    wood_thud_lp: OnePole,
    wood_thud_hp: Biquad,
    non_note_hp: Biquad,
    bridge_dc_hp: Biquad,
    decimator: Decimator2x,
    voicing_a0: Biquad,
    voicing_box: Biquad,
    voicing_air: Biquad,

    sticking: bool,
    slip_sign: f64,
    d_prev: f64,
    tors_x: f64,
    tors_y: f64,

    active: bool,
    releasing: bool,
    lifted: bool,
    plucked: bool,
    note: f64,
    target_note: f64,
    velocity: f64,
    release_velocity: f64,
    release_age: f64,
    bow_dir: f64,
    string: usize,

    bow_env: f64,
    pres_env: f64,
    atk_rate: f64,
    start_delay: usize,
    age: f64,
    strike: f64,

    rebow_timer: f64,
    rebow_dur: f64,
    rebow_from_dir: f64,

    vib_phase: f64,
    vib_wander_phase: f64,
    vib_env: f64,
    trem_phase: f64,
    drift_phase: f64,
    drift_rate: f64,
    drift_depth_cents: f64,
    detune_cents: f64,
    pos_offset: f64,
    pressure_offset: f64,
    arm: [Wander; 3],
    patch: Wander,

    catch_env: f64,
    finger_env: f64,
    legato_dip: f64,
    thump_env: f64,
    thump_phase: f64,
    pre_slip_timer: f64,
    pre_slip_dur: f64,
    preslip_bite_t: f64,
    preslip_bite_dur: f64,
    preslip_bite_amp: f64,
    wood_thud_t: f64,
    wood_thud_dur: f64,
    wood_thud_amp: f64,
    pending_rebow_impulse: bool,
    dance_phase_a: f64,
    dance_phase_b: f64,

    player: PlayerState,
    player_frame: PlayerFrame,
    external_player: bool,
    attack_rng: Rng,
    note_pos_jitter: f64,
    note_pres_jitter: f64,

    manual_pos_smooth: f64,
    manual_pos_prev: f64,
    glide_start: f64,
    glide_phase: f64,
    glide_step: f64,

    /// Per-note controls (MPE): pitch offset in semitones, extra bow force, bow position offset.
    pub bend_st: f64,
    pub pressure_add: f64,
    pub position_add: f64,
    prev_ext_bend: f64,
    ext_bend_env: f64,
    wear: StringWear,
    habit: f64,

    // Slewed dynamic controls (~15 ms one-pole in control_tick) to prevent 20 ms `set` zippering
    bright_s: f64,
    bow_pos_s: f64,
    bow_noise_s: f64,
    bow_catch_s: f64,
    fullness_s: f64,
    bow_pres_s: f64,
    exciter_ssm_s: f64,
    controls_primed: bool,
    last_hp_f0: f64,
    last_f0_hz: f64,
    exciter_ssm: ExciterSsm16,
    exciter_ssm_fe: ExciterSsmFrontend,

    // Bow-stroke micro-envelope state (0 = detached, 1 = string crossing, 2 = legato finger)
    stroke_age: f64,
    stroke_kind: u8,
    stroke_weight: f64,

    // control-rate targets and their audio-rate smoothed values
    ctrl: u32,
    d_t: f64,
    d: f64,
    dv_t: f64,
    dv: f64,
    beta_t: f64,
    beta: f64,
    vb_t: f64,
    vb: f64,
    fb_t: f64,
    fb: f64,
    fb_cap_ratio: f64,
    g_b: f64,
    g_v: f64,
    out_gain_t: f64,
    out_gain: f64,
    noise_amt: f64,
    hiss_gain: f64,
    v0: f64,
    tors_rho: f64,
    tors_a: f64,
    wolf_amt: f64,
    f_soft: f64,
    soft_a: f64,
    kc: f64,
    slips: u32,
    clock: f64,
    first_rel: f64,
    last_rel: f64,
    n_rel: u32,
    iv_sq: f64,
    target_sum: f64,
    target_n: f64,
    lag_trim: f64,
    since_release: f64,
    span: f64,
    force_trim: f64,

    energy: f64,
    non_note: NonNoteEngine,
    non_note_phase: f64,
    prev_note: Option<f64>,
}

const MU_S: f64 = 0.8;
const MU_D: f64 = 0.3;
const CTRL: u32 = 16;
/// Bow speed (wave units) at full expression.
const V_MAX: f64 = 0.25;
/// Share of the Schelleng maximum bow force at `bow_pressure` = 0.5.
const KAPPA: f64 = 0.5;
/// Torsional / transverse admittance ratio and where the twist stops being a spring.
const TORSION: f64 = 0.4;
const TORSION_CORNER: f64 = 3.0;
/// Width of the friction curve's falling part, relative to bow speed.
const V0_REL: f64 = 0.3;
/// The stick-slip corner is launched on the sample grid about a third of a sample late.
const JUNCTION_LAG: f64 = 0.2;

/// Musical expression law: smooth dead zone near zero followed by a natural
/// power-law dynamic curve (~21 dB usable pp..ff range on MIDI CC11).
#[inline]
pub(crate) fn expression_to_speed(e: f64) -> f64 {
    let x = (e.clamp(0.0, 1.0) - 0.12) / 0.88;
    let s = 0.5 * (x + (x * x + 0.002).sqrt());
    s.powf(2.60)
}

impl BowedString {
    pub fn new(kind: InstrumentKind, fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let max_delay = (fs_os / 22.0) as usize + 32;
        let mut hiss_lp = OnePole::new();
        let hiss_lp_hz: f64 = match kind {
            InstrumentKind::Violin => 920.0,
            InstrumentKind::Viola => 4_800.0,
            InstrumentKind::Cello => 640.0,
            InstrumentKind::Bass => 2_000.0,
        };
        hiss_lp.set_cutoff(fs_os, hiss_lp_hz.min(0.42 * fs_os));
        let mut hiss_lp2 = OnePole::new();
        let hiss_lp2_mul = match kind {
            InstrumentKind::Violin => 1.38,
            InstrumentKind::Cello => 1.38,
            _ => 1.15,
        };
        hiss_lp2.set_cutoff(fs_os, (hiss_lp_hz * hiss_lp2_mul).min(0.42 * fs_os));
        let fam_scale = (kind.string_family_physics().2 / 2400.0).clamp(0.45, 1.0);
        let init_f0 = midi_to_hz(kind.open_midi()[2]);
        let bw_q = std::f64::consts::FRAC_1_SQRT_2;
        let hiss_hp_floor = match kind {
            InstrumentKind::Violin | InstrumentKind::Cello => 380.0 * fam_scale,
            _ => 1400.0 * fam_scale,
        };
        let hiss_hp = Biquad::highpass(fs_os, (0.85 * init_f0).max(hiss_hp_floor).clamp(100.0, 4500.0), bw_q);
        let mut noise_lp = OnePole::new();
        noise_lp.set_cutoff(fs_os, 2400.0);
        let friction_hp = Biquad::highpass(fs_os, (0.85 * init_f0).max(750.0 * fam_scale).clamp(60.0, 3500.0), bw_q);
        let mut tick_lp = OnePole::new();
        tick_lp.set_cutoff(fs_os, 1800.0);
        let preslip_hp = Biquad::highpass(fs_out, 1100.0 * fam_scale, bw_q);
        let preslip_lp = Biquad::lowpass(fs_out, 4000.0 * fam_scale, bw_q);
        let mut wood_thud_lp = OnePole::new();
        wood_thud_lp.set_cutoff(fs_out, 680.0 * fam_scale);
        let wood_thud_hp = Biquad::highpass(fs_out, (0.85 * init_f0).max(200.0 * fam_scale).clamp(40.0, 1200.0), bw_q);
        let non_note_hp = Biquad::highpass(fs_out, (0.85 * init_f0).clamp(35.0, 2600.0), bw_q);
        let bridge_dc_hp = Biquad::highpass(fs_out, 18.0, bw_q);
        let (voicing_a0, voicing_box, voicing_air) = match kind {
            InstrumentKind::Cello => (
                // M1 Multi-Pitch Deconvolution cello bridge voicing (all stages strictly within ±4.0 dB):
                // restore warm cello A0 air resonance, clear 575 Hz boxiness, and roll off excess HF glare.
                Biquad::peaking(fs_out, 102.0, 1.35, 2.80),
                Biquad::peaking(fs_out, 575.0, 1.40, -2.60),
                Biquad::high_shelf(fs_out, 3200.0, 0.707, -1.60),
            ),
            _ => (
                Biquad::peaking(fs_out, 270.0, 1.5, 3.2),
                Biquad::peaking(fs_out, 550.0, 1.4, -3.8),
                Biquad::high_shelf(fs_out, 7200.0, 0.707, -2.8),
            ),
        };
        let mut lp_l = OnePole::new();
        lp_l.set_cutoff(fs_os, 10_500.0);
        let long_dc_a = (-TWO_PI * 1_400.0 / fs_os).exp();
        let mut player = PlayerState::new(seed ^ 0x706C_6179_6572_0001);
        let player_frame = player.step(0.0, false, 0.0, 0.5);
        Self {
            kind,
            section: false,
            voicing: Voicing::of(kind, false),
            fs_os,
            delay_b: DelayLine::new(max_delay),
            delay_n: DelayLine::new(max_delay),
            delay_v: DelayLine::new(max_delay),
            lp_bridge: OnePole::new(),
            lp_v: OnePole::new(),
            disp_nut: Allpass1::new(0.0),
            disp_nut2: Allpass1::new(0.0),
            disp_v: Allpass1::new(0.0),
            disp_v2: Allpass1::new(0.0),
            wolf: Biquad::bandpass_peak(fs_os, kind.wolf_hz(), kind.wolf_q()),
            bridge_rock_lo: Biquad::bandpass_peak(fs_os, (2500.0 * fam_scale).clamp(850.0, 3200.0), 3.8),
            bridge_island_hi: Biquad::bandpass_peak(fs_os, (4100.0 * fam_scale).clamp(1300.0, 5200.0), 1.85),
            rock_tilt_s: 0.0,
            vb_ribbon: [0.0; RIBBON_LEN],
            vn_ribbon: [0.0; RIBBON_LEN],
            f_ribbon: [0.0; RIBBON_LEN],
            ribbon_pos: 0,
            ribbon_w: 1.0,
            ribbon_w_cur: 1.0,
            rosin: ThermalElastoPlasticRosin::new(fs_os),
            tap_sticking: true,
            tap_slip_sign: 0.0,
            tap_d_prev: 0.0,
            bridge_y0: [[0.0018, 0.0019], [0.0019, 0.0032]],
            vert_energy: 0.0,
            delay_l: [0.0; LONG_LEN],
            long_pos: 0,
            dl_t: (fs_os / 440.0) / 10.5,
            dl: (fs_os / 440.0) / 10.5,
            g_l: 0.85,
            lp_l,
            long_dc: 0.0,
            long_dc_a,
            long_energy: 0.0,
            noise: PinkNoise::new(seed),
            hiss_rng: Rng::new(seed ^ 0xB0B0),
            hiss_lp,
            hiss_lp2,
            hiss_hp,
            noise_lp,
            friction_hp,
            tick_lp,
            preslip_hp,
            preslip_lp,
            wood_thud_lp,
            wood_thud_hp,
            non_note_hp,
            bridge_dc_hp,
            decimator: Decimator2x::new(fs_os),
            voicing_a0,
            voicing_box,
            voicing_air,
            sticking: true,
            slip_sign: 0.0,
            d_prev: 0.0,
            tors_x: 0.0,
            tors_y: 0.0,
            active: false,
            releasing: false,
            lifted: false,
            plucked: false,
            note: 69.0,
            target_note: 69.0,
            velocity: 0.8,
            release_velocity: 0.5,
            release_age: 0.0,
            bow_dir: 1.0,
            string: 2,
            bow_env: 0.0,
            pres_env: 0.0,
            atk_rate: 1.0,
            start_delay: 0,
            age: 0.0,
            strike: 0.0,
            rebow_timer: 0.0,
            rebow_dur: 0.055,
            rebow_from_dir: 1.0,
            vib_phase: 0.0,
            vib_wander_phase: (seed as f64 * 0.6180339887) % TWO_PI,
            vib_env: 0.0,
            trem_phase: (seed as f64 * 0.7548776662) % TWO_PI,
            drift_phase: 0.0,
            drift_rate: 0.19,
            drift_depth_cents: 0.0,
            detune_cents: 0.0,
            pos_offset: 0.0,
            pressure_offset: 0.0,
            arm: [Wander::new(seed ^ 0x51), Wander::new(seed ^ 0xA2), Wander::new(seed ^ 0xF3)],
            patch: Wander::new(seed ^ 0x1234_5678),
            catch_env: 0.0,
            finger_env: 0.0,
            legato_dip: 0.0,
            thump_env: 0.0,
            thump_phase: 0.0,
            pre_slip_timer: 0.0,
            pre_slip_dur: 0.012,
            preslip_bite_t: 0.0,
            preslip_bite_dur: 0.0,
            preslip_bite_amp: 0.0,
            wood_thud_t: 0.0,
            wood_thud_dur: 0.0,
            wood_thud_amp: 0.0,
            pending_rebow_impulse: false,
            dance_phase_a: (seed as f64 * 0.3819660113) % TWO_PI,
            dance_phase_b: (seed as f64 * 0.8541019662) % TWO_PI,
            player,
            player_frame,
            external_player: false,
            attack_rng: Rng::new(seed ^ 0x4E6F_7465_4A69_7474),
            note_pos_jitter: 0.0,
            note_pres_jitter: 0.0,
            manual_pos_smooth: 0.5,
            manual_pos_prev: 0.5,
            glide_start: 0.0,
            glide_phase: 1.0,
            glide_step: 0.0,
            bend_st: 0.0,
            pressure_add: 0.0,
            position_add: 0.0,
            prev_ext_bend: 0.0,
            ext_bend_env: 0.0,
            wear: StringWear::default(),
            habit: 1.0,
            bright_s: 0.5,
            bow_pos_s: 0.11,
            bow_noise_s: 0.5,
            bow_catch_s: 0.5,
            fullness_s: 0.5,
            bow_pres_s: 0.5,
            exciter_ssm_s: 0.0,
            controls_primed: false,
            last_hp_f0: 0.0,
            last_f0_hz: 440.0,
            exciter_ssm: ExciterSsm16::identity_zero(fs_out),
            exciter_ssm_fe: ExciterSsmFrontend::new(fs_out),
            stroke_age: 0.0,
            stroke_kind: 0,
            stroke_weight: 0.0,
            ctrl: 0,
            d_t: fs_os / 440.0,
            d: fs_os / 440.0,
            dv_t: fs_os / 440.0 * 0.9982,
            dv: fs_os / 440.0 * 0.9982,
            beta_t: 0.1,
            beta: 0.1,
            vb_t: 0.0,
            vb: 0.0,
            fb_t: 0.0,
            fb: 0.0,
            fb_cap_ratio: 10.0,
            g_b: 0.99,
            g_v: 0.90,
            out_gain_t: 1.0,
            out_gain: 1.0,
            noise_amt: 0.0,
            hiss_gain: 0.0,
            v0: 0.05,
            tors_rho: TORSION,
            tors_a: 0.9,
            wolf_amt: 0.0,
            f_soft: 0.0,
            soft_a: 1.0,
            kc: 14.0,
            slips: 0,
            clock: 0.0,
            first_rel: 0.0,
            last_rel: 0.0,
            n_rel: 0,
            iv_sq: 0.0,
            target_sum: 0.0,
            target_n: 0.0,
            lag_trim: 0.0,
            since_release: 0.0,
            span: 0.0,
            force_trim: 1.0,
            energy: 0.0,
            non_note: NonNoteEngine::new(NonNoteProfile::BowedString, fs_out, seed ^ 0x4E6F_6E4E_6F74_6501),
            non_note_phase: 0.0,
            prev_note: None,
        }
    }

    /// Age this string and the hair that plays it.
    pub fn set_wear(&mut self, w: StringWear) {
        self.wear = w;
        // the bridge is not rigid at the main body resonance (wolf)
        self.wolf.set_coeffs_from(Biquad::bandpass_peak(self.fs_os, self.kind.wolf_hz(), self.kind.wolf_q()));
    }

    /// Install causal `ExciterSSM-16` weights on this string (zero heap allocations,
    /// deterministic state reset, strict `alpha_max <= 0.25` energy passivity).
    pub fn set_exciter_ssm_weights(&mut self, weights: ExciterSsmWeights16) {
        self.exciter_ssm = ExciterSsm16::new(self.fs_os * 0.5, weights);
        self.exciter_ssm_fe.reset();
    }

    /// Borrow the active `ExciterSSM-16` weights on this string.
    pub fn exciter_ssm_weights(&self) -> &ExciterSsmWeights16 {
        self.exciter_ssm.weights()
    }

    /// A member of a section is voiced against the section reference.
    pub(crate) fn set_section(&mut self, section: bool) {
        self.section = section;
        self.voicing = Voicing::of(self.kind, section);
        // many players average their habits out
        self.habit = if section { 0.5 } else { 1.0 };
    }

    pub fn is_active(&self) -> bool {
        self.active
    }

    /// Still being bowed or held (not in its release).
    pub fn is_held(&self) -> bool {
        self.active && !self.releasing
    }

    pub fn set_humanize(
        &mut self,
        detune_cents: f64,
        pos_offset: f64,
        pressure_offset: f64,
        vib_phase: f64,
        drift_rate: f64,
        drift_depth_cents: f64,
    ) {
        self.detune_cents = detune_cents;
        self.pos_offset = pos_offset;
        self.pressure_offset = pressure_offset;
        self.vib_phase = vib_phase % TWO_PI;
        self.drift_rate = drift_rate;
        self.drift_depth_cents = drift_depth_cents;
    }

    pub(crate) fn humanize_state(&self) -> (f64, f64, f64, f64, f64) {
        (self.pos_offset, self.pressure_offset, self.vib_phase, self.drift_rate, self.drift_depth_cents)
    }

    /// The bow, already moving, lands on this string (legato string crossing).
    pub fn note_on_crossing(&mut self, note: f64, velocity: f64, p: &ViolinParams, start_delay_out: usize) {
        let dir = self.bow_dir;
        self.note_on_inner(note, velocity, p, start_delay_out, false);
        self.bow_dir = dir;
        self.bow_env = self.bow_env.max(0.45);
        self.pres_env = self.pres_env.max(0.55);
        self.atk_rate = (self.atk_rate * 2.5).min(1.0);
        self.catch_env *= 0.4;
        self.thump_env = 0.0;
        self.pre_slip_timer = 0.0;
        self.preslip_bite_t = 0.0;
        self.preslip_bite_dur = 0.0;
        self.preslip_bite_amp = 0.0;
        self.wood_thud_t = 0.0;
        self.wood_thud_dur = 0.0;
        self.wood_thud_amp = 0.0;
        self.pending_rebow_impulse = false;
        if !self.external_player {
            self.player.bow_arm.dir = dir;
            self.player.bow_arm.coast_timer = 0.0;
            self.player.note_on(note.round().clamp(0.0, 127.0) as u8, velocity.clamp(0.02, 1.0), false);
        }
        self.age = 1.0; // no accent inside a slur
        // Subtle angular bow-arm landing weight on string crossing (heavier on lower strings).
        self.stroke_age = 0.0;
        self.stroke_kind = 1;
        self.stroke_weight = ((0.50 + 0.50 * self.velocity) * (1.0 + 0.08 * (3 - self.string) as f64)).clamp(0.30, 1.15);
    }

    /// A sequencer often sends the old key-up just before the new key-down.
    /// The bow can continue the same stroke while the hair is still in contact.
    /// Gaps >= 10 ms (e.g. deliberate 12 ms detached bow-change gaps) break the slur cleanly.
    pub(crate) fn rejoin(&mut self, note: f64, p: &ViolinParams) -> Option<u8> {
        if self.active && self.releasing && !self.plucked && !self.lifted
            && self.release_age < 0.010 && self.release_velocity <= 0.8
            && p.bow_lift == BowLift::OffString && p.articulation == Articulation::Arco
            && self.target_note != note && self.start_delay == 0 && self.bow_env > 0.5
        {
            self.releasing = false;
            Some(self.target_note as u8)
        } else {
            None
        }
    }

    pub(crate) fn bow_direction(&self) -> f64 { self.bow_dir }

    pub(crate) fn follow_bow(&mut self, direction: f64) {
        self.bow_dir = direction;
        self.rebow_timer = 0.0;
    }

    pub(crate) fn set_player_frame(&mut self, frame: PlayerFrame) {
        self.external_player = true;
        self.player_frame = frame;
    }

    fn clear(&mut self) {
        self.delay_b.clear();
        self.delay_n.clear();
        self.delay_v.clear();
        self.lp_bridge.reset();
        self.lp_v.reset();
        self.disp_nut.reset();
        self.disp_nut2.reset();
        self.disp_v.reset();
        self.disp_v2.reset();
        self.wolf.reset();
        self.bridge_rock_lo.reset();
        self.bridge_island_hi.reset();
        self.rock_tilt_s = 0.0;
        self.vb_ribbon = [0.0; RIBBON_LEN];
        self.vn_ribbon = [0.0; RIBBON_LEN];
        self.f_ribbon = [0.0; RIBBON_LEN];
        self.ribbon_pos = 0;
        self.rosin.reset();
        self.tap_sticking = true;
        self.tap_slip_sign = 0.0;
        self.tap_d_prev = 0.0;
        self.vert_energy = 0.0;
        self.delay_l = [0.0; LONG_LEN];
        self.long_pos = 0;
        self.lp_l.reset();
        self.long_dc = 0.0;
        self.long_energy = 0.0;
        self.hiss_lp.reset();
        self.hiss_lp2.reset();
        self.hiss_hp.reset();
        self.friction_hp.reset();
        self.preslip_hp.reset();
        self.preslip_lp.reset();
        self.wood_thud_lp.reset();
        self.wood_thud_hp.reset();
        self.non_note_hp.reset();
        self.bridge_dc_hp.reset();
        self.last_hp_f0 = 0.0;
        self.preslip_bite_t = 0.0;
        self.preslip_bite_dur = 0.0;
        self.preslip_bite_amp = 0.0;
        self.wood_thud_t = 0.0;
        self.wood_thud_dur = 0.0;
        self.wood_thud_amp = 0.0;
        self.pending_rebow_impulse = false;
        self.voicing_a0.reset();
        self.voicing_box.reset();
        self.voicing_air.reset();
        self.exciter_ssm.reset();
        self.exciter_ssm_fe.reset();
        self.prev_ext_bend = 0.0;
        self.ext_bend_env = 0.0;
        self.bow_env = 0.0;
        self.pres_env = 0.0;
        self.vb = 0.0;
        self.fb = 0.0;
        self.sticking = true;
        self.slip_sign = 0.0;
        self.tors_x = 0.0;
        self.tors_y = 0.0;
        self.f_soft = 0.0;
        self.d_prev = 0.0;
        self.energy = 0.0;
        self.vib_env = 0.0;
        self.controls_primed = false;
        self.stroke_age = 0.0;
        self.stroke_kind = 0;
        self.stroke_weight = 0.0;
    }

    /// Silence at once (panic).
    pub fn kill(&mut self) {
        self.clear();
        self.decimator.reset();
        self.non_note.reset();
        self.active = false;
        self.releasing = false;
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &ViolinParams, start_delay_out: usize) {
        self.note_on_inner(note, velocity, p, start_delay_out, true);
    }

    fn note_on_inner(&mut self, note: f64, velocity: f64, p: &ViolinParams, start_delay_out: usize, detached: bool) {
        let struck = matches!(p.articulation, Articulation::Pizzicato | Articulation::ColLegno);
        let fresh = !self.active;
        let vel = velocity.clamp(0.02, 1.0);
        if let Some(prev) = self.prev_note {
            let semitone_leap = note - prev;
            if semitone_leap.abs() >= 2.0 {
                self.non_note.trigger_finger_slide(semitone_leap, vel);
            }
        }
        if detached {
            self.non_note.trigger_body_tap(vel);
        }
        self.prev_note = Some(note);
        if fresh {
            self.clear();
            self.decimator.reset();
            self.note = note;
        } else if struck || (note - self.note).abs() > 0.01 {
            // A string that is still ringing is stopped by the finger or the new
            // stroke: keep the waves (no click), move the pitch.
            self.note = note;
        }
        self.active = true;
        self.releasing = false;
        self.lifted = false;
        self.plucked = struck;
        self.target_note = note;
        self.velocity = velocity.clamp(0.02, 1.0);
        if detached && !fresh && p.articulation == Articulation::Arco {
            // Re-articulate cleanly across short detached bow-change gaps:
            // the wrist momentarily lightens bow force as direction turns so the
            // ringing Helmholtz wave reverses without crushed subharmonic scratch.
            self.bow_env = self.bow_env.min(0.45);
            self.pres_env = self.pres_env.min(0.42);
            self.fb *= 0.45;
        }
        if detached {
            self.stroke_age = 0.0;
            self.stroke_kind = 0;
            self.stroke_weight = (0.45 + 0.55 * self.velocity).clamp(0.25, 1.0);
        }
        // A section's staggered attack cannot silence an existing vibration.
        self.start_delay = if fresh || struck { start_delay_out } else { 0 };
        self.age = 0.0;
        self.force_trim = 1.0;
        self.slips = 0;
        self.span = 0.0;
        self.n_rel = 0;
        self.iv_sq = 0.0;
        self.target_sum = 0.0;
        self.target_n = 0.0;
        if fresh {
            self.lag_trim = 0.0;
        }
        self.glide_phase = 1.0;
        self.string = string_for(self.kind, note, p.alt_fingering);

        // Deterministic per-note stochastic attack jitter.
        let atk_jitter = 1.0 + 0.12 * self.attack_rng.next_bipolar();
        let catch_jitter = 1.0 + 0.15 * self.attack_rng.next_bipolar();
        let preslip_jitter = 0.0025 * self.attack_rng.next_bipolar();
        self.note_pos_jitter = 0.004 * self.attack_rng.next_bipolar();
        self.note_pres_jitter = 0.035 * self.attack_rng.next_bipolar();
        let thump_jitter = 1.0 + 0.20 * self.attack_rng.next_bipolar();

        if !self.external_player {
            self.player.note_on(note.round().clamp(0.0, 127.0) as u8, self.velocity, true);
        }
        self.bow_dir = if p.articulation == Articulation::Arco {
            if self.external_player { -self.bow_dir } else { self.player.bow_arm.dir }
        } else {
            self.bow_dir
        };

        // Attack: bow speed approaches its target exponentially; low strings and
        // soft key strikes are slower (measured -3 dB times, 30-110 ms).
        let f_rel = midi_to_hz(note) / midi_to_hz(self.kind.open_midi()[2]);
        let character = 4f64.powf(0.5 - p.attack.clamp(0.0, 1.0));
        let attack_sec = self.voicing.atk_tau * f_rel.powf(-0.2) * (1.0 + 0.6 * (0.79 - self.velocity).max(0.0)) * character * atk_jitter;
        self.atk_rate = (CTRL as f64 / (attack_sec.max(0.002) * self.fs_os)).min(1.0);
        self.ctrl = 0;
        let init_bend = p.pitch_bend + self.bend_st;
        self.prev_ext_bend = init_bend;
        self.ext_bend_env = (init_bend.abs() / 0.04).clamp(0.0, 1.0);
        self.control_tick(p);
        if fresh {
            self.d = self.d_t;
            self.dv = self.dv_t;
            self.dl = self.dl_t;
            self.beta = self.beta_t;
            self.ribbon_w_cur = self.ribbon_w;
            self.out_gain = self.out_gain_t;
        }
        self.catch_env = (0.55 + 0.45 * self.velocity) * catch_jitter;
        if p.articulation == Articulation::Arco {
            self.pre_slip_dur = (0.005 + 0.015 * (1.0 - self.velocity) + preslip_jitter).clamp(0.005, 0.020);
            self.pre_slip_timer = self.pre_slip_dur;
            if detached {
                let acc_boost = 1.0
                    + 0.45 * p.accent.clamp(0.0, 1.0) * (self.velocity - p.expression + 0.18).clamp(0.0, 1.0);
                self.preslip_bite_dur = (0.014 + 0.006 * (1.0 - self.velocity) + 0.5 * preslip_jitter).clamp(0.012, 0.020);
                self.preslip_bite_t = 0.0;
                self.preslip_bite_amp = (0.55 + 0.45 * self.velocity) * acc_boost * catch_jitter;
                self.wood_thud_t = 0.0;
                self.wood_thud_dur = 0.022;
                self.wood_thud_amp = 0.020
                    * self.velocity
                    * acc_boost
                    * (0.35 + 0.65 * p.bow_catch.clamp(0.0, 1.0))
                    * (0.75 + 0.35 * self.player_frame.frog_weight)
                    * thump_jitter;
            } else {
                self.preslip_bite_t = 0.0;
                self.preslip_bite_dur = 0.0;
                self.preslip_bite_amp = 0.0;
                self.wood_thud_t = 0.0;
                self.wood_thud_dur = 0.0;
                self.wood_thud_amp = 0.0;
            }
            let open_m = self.kind.open_midi()[self.string];
            let is_stopped = if (note - open_m) > 0.25 { 1.0 } else { 0.25 };
            self.thump_env = 0.0045 * self.velocity * is_stopped * (0.25 + 0.75 * p.bow_catch.clamp(0.0, 1.0)) * thump_jitter;
            self.thump_phase = 0.0;
        } else {
            self.pre_slip_timer = 0.0;
            self.preslip_bite_t = 0.0;
            self.preslip_bite_dur = 0.0;
            self.preslip_bite_amp = 0.0;
            self.wood_thud_t = 0.0;
            self.wood_thud_dur = 0.0;
            self.wood_thud_amp = 0.0;
            self.thump_env = 0.0;
        }
        match p.articulation {
            Articulation::Pizzicato => self.pluck(self.velocity),
            Articulation::ColLegno => self.strike = 1.0,
            _ => {}
        }
    }

    /// Pluck: the string is released from a triangle held at the plucking point.
    /// In travelling velocity waves that is a constant on each segment, rounded
    /// by the width of the finger. A hard pluck pulls the string far enough to
    /// slap the fingerboard on its way back (Bartok pizzicato).
    fn pluck(&mut self, velocity: f64) {
        let nb = ((self.d * self.beta).round() as usize).clamp(3, 8192);
        let nn = ((self.d * (1.0 - self.beta)).round() as usize).clamp(3, 16384);
        let amp = 0.035 * (0.2 + 0.8 * velocity.powf(1.4));
        let (ab, an) = (amp / self.beta.max(0.05), amp / (1.0 - self.beta));
        let width = 0.22 - 0.14 * velocity;
        let soft = |i: usize, n: usize| ((i.min(n - 1 - i) as f64 + 0.5) / (width * n as f64 + 1.5)).min(1.0);
        for i in 0..nb {
            self.delay_b.write(ab * soft(i, nb));
        }
        for i in 0..nn {
            self.delay_n.write(an * soft(i, nn));
        }
        self.strike = if velocity > 0.9 { -(velocity - 0.9) * 10.0 } else { 0.0 };
        self.energy = amp;
    }

    /// Legato / portamento finger transition without stopping the bow.
    pub fn glide_to(&mut self, note: f64, p: &ViolinParams) {
        if self.active && !self.releasing {
            let semitone_leap = note - self.note;
            if semitone_leap.abs() >= 2.0 {
                self.non_note.trigger_finger_slide(semitone_leap, self.velocity);
            }
            self.prev_note = Some(note);
            self.target_note = note;
            // Finite finger travel with zero speed at each end. A one-pole
            // glide used to need four times the selected time to settle.
            self.glide_start = self.note;
            self.glide_phase = 0.0;
            let ms = p.portamento_ms.max(5.0 + (note - self.note).abs());
            self.glide_step = CTRL as f64 / (0.001 * ms * self.fs_os);
            self.finger_env = 0.85;
            self.legato_dip = 0.14;
            self.stroke_age = 0.0;
            self.stroke_kind = 2;
            self.stroke_weight = (0.35 + 0.35 * self.velocity).clamp(0.20, 0.75);
        }
    }

    /// Trigger a velocity-scaled damped bridge-wood thud + brief pre-slip rosin bite
    /// directly into the body input on bow-direction reversals (up-bow <-> down-bow).
    #[inline]
    fn trigger_bow_reversal_impulse(&mut self, p: &ViolinParams) {
        let rev_vel = (0.35 + 0.65 * self.velocity) * (0.20 + 0.80 * expression_to_speed(p.expression).powf(0.45));
        let jitter = 1.0 + 0.15 * self.attack_rng.next_bipolar();
        let catch = p.bow_catch.clamp(0.0, 1.0);
        let frog = 0.75 + 0.35 * self.player_frame.frog_weight;
        self.wood_thud_t = 0.0;
        self.wood_thud_dur = 0.016;
        self.wood_thud_amp = 0.006 * rev_vel * (0.35 + 0.65 * catch) * frog * jitter;
        if self.preslip_bite_dur <= 0.0 {
            self.preslip_bite_dur = (0.007 + 0.005 * (1.0 - self.velocity)).clamp(0.006, 0.013);
            self.preslip_bite_t = 0.0;
            self.preslip_bite_amp = (0.08 + 0.12 * rev_vel) * frog * jitter;
        }
        self.catch_env = self.catch_env.max(0.22 * rev_vel);
    }

    /// Bow-direction reversal (down-bow <-> up-bow).
    pub fn rebow(&mut self) {
        if self.active && !self.releasing {
            self.rebow_from_dir = self.bow_dir;
            self.bow_dir = -self.bow_dir;
            self.rebow_timer = self.rebow_dur;
            self.catch_env = 0.65;
            self.pending_rebow_impulse = true;
            self.stroke_age = 0.0;
            self.stroke_kind = 0;
            self.stroke_weight = (0.40 + 0.45 * self.velocity).clamp(0.25, 0.90);
            if !self.external_player {
                self.player.bow_arm.reverse_on_note(true);
            }
        }
    }

    pub fn note_off(&mut self) {
        self.note_off_velocity(0.5);
    }

    /// Release velocity: a fast key release stops the bow on the string, a slow
    /// one lets it sail off.
    pub fn note_off_velocity(&mut self, release_velocity: f64) {
        if self.active {
            if !self.releasing {
                self.release_age = 0.0;
                if !self.external_player {
                    self.player.note_off();
                }
            }
            self.releasing = true;
            self.release_velocity = release_velocity.clamp(0.0, 1.0);
        }
    }

    /// One output-rate sample of bridge force.
    #[inline]
    pub fn process_sample(&mut self, p: &ViolinParams) -> f64 {
        if !self.active {
            return 0.0;
        }
        if self.start_delay > 0 {
            self.start_delay -= 1;
            return 0.0;
        }
        let s0 = self.tick_os(p);
        let s1 = self.tick_os(p);
        let bridge = self.bridge_dc_hp.process(self.decimator.decimate(s0, s1));

        let f0_inc = TWO_PI * 2.0 / self.d.max(8.0);
        self.non_note_phase += f0_inc;
        if self.non_note_phase >= TWO_PI {
            self.non_note_phase -= TWO_PI;
        }
        let sounding = self.active && !self.releasing && !self.lifted;
        let speed_ratio = (self.vb.abs() / V_MAX).clamp(0.0, 1.0);
        let target_env = if self.plucked {
            (self.energy * 12.0).clamp(0.0, 1.0)
        } else {
            // Scale broadband rosin/non-note scrape with true physical bow speed so pp
            // remains velvety instead of drowning in fixed-floor scrape noise.
            (self.bow_env * speed_ratio.powf(0.85)).clamp(0.0, 1.0)
        };
        let nn_amt = (0.10 + 0.90 * self.bow_noise_s).clamp(0.0, 1.5);
        let nn = self.non_note.tick(self.non_note_phase, target_env, sounding, nn_amt);
        // Pitch-tracked 2nd-order Butterworth high-pass (~0.85 * f0) keeps broadband rosin
        // and mechanical scrape in the bridge-hill/air bands without dumping sub-f0 mud.
        let air_gain = if !self.section {
            match self.kind {
                InstrumentKind::Violin => 0.0040,
                InstrumentKind::Cello => 0.0042,
                _ => 0.0045,
            }
        } else {
            0.0045
        };
        let nn_filtered = self.non_note_hp.process(
            nn.resonator_in * 0.015 + (nn.direct_out + nn.taper_air * 0.85) * air_gain,
        );
        let mut out = bridge + nn_filtered * self.out_gain;
        // Inject brief detached pre-slip rosin bite (0-20 ms, band-limited 1.1-3.4 kHz)
        // scaled by physical bow speed for crisp horsehair articulation without gritty glare.
        if self.preslip_bite_dur > 0.0 && self.preslip_bite_t < self.preslip_bite_dur {
            self.preslip_bite_t += 2.0 / self.fs_os;
            let u = (self.preslip_bite_t / self.preslip_bite_dur).clamp(0.0, 1.0);
            let env = (u / 0.25) * (1.0 - u / 0.25).exp() * 0.5 * (1.0 + (std::f64::consts::PI * u).cos());
            let bite_raw = self.preslip_lp.process(self.preslip_hp.process(self.hiss_rng.next_bipolar()));
            let dyn_scale = 0.25 + 0.75 * expression_to_speed(p.expression).powf(0.45);
            let bite_gain = 0.26
                * self.preslip_bite_amp
                * dyn_scale
                * self.bow_catch_s
                * (0.30 + 0.70 * self.bow_noise_s)
                * self.out_gain;
            out += bite_raw * env * bite_gain;
            if self.preslip_bite_t >= self.preslip_bite_dur {
                self.preslip_bite_dur = 0.0;
            }
        }
        // Damped bridge-wood thud injected directly into ViolinBody on bow-direction
        // reversals and detached accented attacks for crisp human articulation.
        if self.wood_thud_dur > 0.0 && self.wood_thud_t < self.wood_thud_dur {
            let dt_out = 2.0 / self.fs_os;
            self.wood_thud_t += dt_out;
            let t = self.wood_thud_t;
            let u = (t / self.wood_thud_dur).clamp(0.0, 1.0);
            let rise = 1.0 - (-t / 0.0012).exp();
            let fade = 0.5 * (1.0 + (std::f64::consts::PI * u * u).cos());
            let dec1 = (-t / 0.0065).exp();
            let dec2 = (-t / 0.0032).exp();
            let (f1, f2) = match self.kind {
                InstrumentKind::Violin => (255.0, 520.0),
                InstrumentKind::Viola => (205.0, 420.0),
                InstrumentKind::Cello => (122.0, 255.0),
                InstrumentKind::Bass => (74.0, 158.0),
            };
            let wood_noise = self.wood_thud_lp.process(self.hiss_rng.next_bipolar());
            let body_thud = self.wood_thud_hp.process(
                rise
                    * fade
                    * (dec1 * (TWO_PI * f1 * t).sin()
                        + 0.45 * dec2 * (TWO_PI * f2 * t).sin()
                        + 0.25 * dec2 * wood_noise),
            );
            out += body_thud * self.wood_thud_amp * self.out_gain;
            if self.wood_thud_t >= self.wood_thud_dur {
                self.wood_thud_dur = 0.0;
            }
        }
        if matches!(self.kind, InstrumentKind::Violin | InstrumentKind::Cello) && !self.section && !p.raw_bridge {
            out = self.voicing_air.process(self.voicing_box.process(self.voicing_a0.process(out)));
        }
        let ssm_mix = self.exciter_ssm_s.clamp(0.0, 1.0);
        if ssm_mix > 0.0 && !p.raw_bridge {
            let x = self.exciter_ssm_fe.step(out, self.last_f0_hz);
            let e_phys = x[0].hypot(x[1]);
            let du_s = self.exciter_ssm.tick_with_energy(x, e_phys);
            out += ssm_mix * (du_s / EXCITER_SSM_BRIDGE_NORM);
        }
        out
    }

    /// Gestures, pitch and loop losses, every `CTRL` oversampled ticks.
    fn control_tick(&mut self, p: &ViolinParams) {
        let dt = CTRL as f64 / self.fs_os;
        // Smoothly slew dynamic performance controls (~15 ms) so rapid 20 ms `set` steps never zipper.
        let p_bright = p.brightness.clamp(0.0, 1.0);
        let p_bow_pos = p.bow_position.clamp(0.01, 0.45);
        let p_bow_noise = p.bow_noise.clamp(0.0, 1.0);
        let p_bow_catch = p.bow_catch.clamp(0.0, 1.0);
        let p_fullness = p.fullness.clamp(0.0, 1.0);
        let p_bow_pres = p.bow_pressure.clamp(0.0, 1.0);
        let p_exciter_ssm = p.exciter_ssm.clamp(0.0, 1.0);
        if !self.controls_primed {
            self.bright_s = p_bright;
            self.bow_pos_s = p_bow_pos;
            self.bow_noise_s = p_bow_noise;
            self.bow_catch_s = p_bow_catch;
            self.fullness_s = p_fullness;
            self.bow_pres_s = p_bow_pres;
            self.exciter_ssm_s = p_exciter_ssm;
            self.controls_primed = true;
        } else {
            let ctrl_alpha = 1.0 - (-dt / 0.015).exp();
            self.bright_s += ctrl_alpha * (p_bright - self.bright_s);
            self.bow_pos_s += ctrl_alpha * (p_bow_pos - self.bow_pos_s);
            self.bow_noise_s += ctrl_alpha * (p_bow_noise - self.bow_noise_s);
            self.bow_catch_s += ctrl_alpha * (p_bow_catch - self.bow_catch_s);
            self.fullness_s += ctrl_alpha * (p_fullness - self.fullness_s);
            self.bow_pres_s += ctrl_alpha * (p_bow_pres - self.bow_pres_s);
            self.exciter_ssm_s += ctrl_alpha * (p_exciter_ssm - self.exciter_ssm_s);
        }
        let vo = self.voicing;
        let w = self.wear;
        self.age += dt;
        self.stroke_age = (self.stroke_age + dt).min(10.0);
        if !self.external_player {
            let bow_speed_norm = if p.articulation == Articulation::Arco && !p.manual_bowing && p.tremolo_depth <= 0.02 {
                0.22 + 0.14 * expression_to_speed(p.expression)
            } else {
                0.0
            };
            self.player_frame = self.player.step(dt, self.is_held(), bow_speed_norm, self.bow_pres_s);
        }
        let frame = self.player_frame;
        if self.pending_rebow_impulse {
            self.pending_rebow_impulse = false;
            if p.articulation == Articulation::Arco && self.is_held() {
                self.trigger_bow_reversal_impulse(p);
            }
        }
        if p.articulation == Articulation::Arco && !p.manual_bowing && p.tremolo_depth <= 0.02 && self.rebow_timer <= 0.0 {
            let prev_dir = self.bow_dir;
            self.bow_dir = frame.bow_dir;
            if self.is_held() && self.age > 0.025 && prev_dir * self.bow_dir < 0.0 {
                // Smooth cosine zero-crossing reversal instead of instantaneous +V -> -V slam.
                self.rebow_from_dir = prev_dir;
                self.rebow_dur = 0.014;
                self.rebow_timer = self.rebow_dur;
                self.trigger_bow_reversal_impulse(p);
            }
        }
        if self.glide_phase < 1.0 {
            self.glide_phase = (self.glide_phase + self.glide_step).min(1.0);
            let t = self.glide_phase;
            self.note = self.glide_start + (self.target_note - self.glide_start) * t * t * (3.0 - 2.0 * t);
        }

        let adv = |ph: &mut f64, hz: f64| {
            *ph += TWO_PI * hz * dt;
            if *ph >= TWO_PI {
                *ph -= TWO_PI;
            }
        };
        adv(&mut self.vib_wander_phase, 0.53);
        let vib_rate = p.vibrato_rate.max(0.1) * (1.0 + 0.06 * self.vib_wander_phase.sin());
        // The hand is never perfectly still: about a cent of tremor at the vibrato rate.
        let vib_depth = p.vibrato_depth * (1.0 + 0.16 * (self.vib_wander_phase * 0.7).cos()) + 0.8;
        adv(&mut self.vib_phase, vib_rate);
        adv(&mut self.trem_phase, p.tremolo_rate.max(0.1));
        adv(&mut self.drift_phase, self.drift_rate);
        adv(&mut self.dance_phase_a, 2.37);
        adv(&mut self.dance_phase_b, 3.83);
        self.vib_env += (1.0 - self.vib_env) * (dt / p.vibrato_onset.max(0.005)).min(1.0);

        let k = CTRL as f64;
        self.catch_env *= 0.99972f64.powf(k);
        self.finger_env *= 0.99925f64.powf(k);
        self.legato_dip *= (-dt / 0.020).exp();

        let unsteady = p.bow_unsteady.clamp(0.0, 1.0);
        let (arm_v, arm_f, arm_x) = (self.arm[0].next(dt, 2.3), self.arm[1].next(dt, 1.7), self.arm[2].next(dt, 0.9));
        // Subtle orthogonal bow-contact & hair-tilt micro-dance during sustain (wakes partial CV_h2_4
        // without disturbing fundamental pitch).
        let dance_pos = (0.58 * self.dance_phase_a.sin() + 0.36 * (self.dance_phase_a * 1.618).cos() + 0.42 * arm_x) * self.bow_env;
        let dance_tilt = (0.56 * self.dance_phase_b.sin() + 0.36 * (self.dance_phase_b * 1.414).cos() + 0.24 * (self.dance_phase_b * 2.47).sin() + 0.42 * arm_f) * self.bow_env;

        // Pitch.
        // Detect active external pitch bend (e.g. controller or real-performance vibrato)
        // with a slow release so zero-crossings don't re-enable autonomous VibratoBloom.
        let ext_bend = p.pitch_bend + self.bend_st;
        let bend_level = (ext_bend.abs() / 0.04).clamp(0.0, 1.0);
        let bend_motion = ((ext_bend - self.prev_ext_bend).abs() / (0.08 * dt.max(1e-5))).clamp(0.0, 1.0);
        let bend_activity = bend_level.max(bend_motion);
        self.prev_ext_bend = ext_bend;
        let env_tau = if bend_activity > self.ext_bend_env { 0.015 } else { 0.35 };
        self.ext_bend_env += (bend_activity - self.ext_bend_env) * (dt / env_tau).min(1.0);
        let auto_vib_scale = (1.0 - self.ext_bend_env).clamp(0.0, 1.0);

        let pos_vib_scale = match self.kind {
            InstrumentKind::Cello => {
                // High thumb-position cello (above A4 / MIDI 69): tighter finger spacing
                // naturally narrows autonomous vibrato so the pitch center stays focused.
                1.0 / (1.0 + 0.14 * (self.note - 69.0).max(0.0))
            }
            InstrumentKind::Violin => {
                // Low G-string first position: calmer autonomous vibrato keeps ff pitch center focused.
                1.0 - 0.18 * ((62.0 - self.note) / 7.0).clamp(0.0, 1.0)
            }
            _ => 1.0,
        };
        let vib_sin = self.vib_phase.sin();
        let pc = ((self.note.round() as i32).rem_euclid(12)) as usize;
        let cents = self.detune_cents
            + p.micro_tuning_cents[pc]
            + self.drift_depth_cents * self.drift_phase.sin()
            + vib_depth * self.vib_env * vib_sin
            + frame.vibrato_cents * auto_vib_scale * pos_vib_scale
            + frame.intonation_cents
            + self.habit * self.kind.intonation_cents(self.note)
            + w.detune[self.string]
            + w.falseness * 9.0 * (arm_x + 0.6 * (self.vib_wander_phase * 3.1).sin());
        let harm_mult = p.harmonics.multiple();
        let tune_ratio = (p.tuning_hz / 440.0).clamp(0.8, 1.25);
        let f0 = (midi_to_hz(self.note + p.pitch_bend + self.bend_st + cents / 100.0) * tune_ratio * harm_mult)
            .clamp(22.0, 0.09 * self.fs_os);
        self.last_f0_hz = f0;

        // Update pitch-tracked 2nd-order Butterworth high-pass filters (~0.85 * f0) on broadband
        // rosin/friction/scrape components whenever f0 shifts by > 0.5%.
        if (f0 - self.last_hp_f0).abs() > 0.005 * self.last_hp_f0.max(20.0) {
            self.last_hp_f0 = f0;
            let fs_out = self.fs_os * 0.5;
            let fam_scale = (self.kind.string_family_physics().2 / 2400.0).clamp(0.45, 1.0);
            let bw_q = std::f64::consts::FRAC_1_SQRT_2;
            let sub_f0_hz = (0.85 * f0).clamp(35.0, 2600.0);
            self.non_note_hp.set_coeffs_from(Biquad::highpass(fs_out, sub_f0_hz, bw_q));
            self.wood_thud_hp.set_coeffs_from(Biquad::highpass(
                fs_out,
                (0.85 * f0).max(200.0 * fam_scale).clamp(40.0, 1200.0),
                bw_q,
            ));
            self.friction_hp.set_coeffs_from(Biquad::highpass(
                self.fs_os,
                (0.85 * f0).max(750.0 * fam_scale).clamp(60.0, 3500.0),
                bw_q,
            ));
            let hiss_hp_floor = match self.kind {
                InstrumentKind::Violin | InstrumentKind::Cello => 380.0 * fam_scale,
                _ => 1400.0 * fam_scale,
            };
            self.hiss_hp.set_coeffs_from(Biquad::highpass(
                self.fs_os,
                (0.85 * f0).max(hiss_hp_floor).clamp(100.0, 4500.0),
                bw_q,
            ));
        }

        // String: corner lowpass at a harmonic number, flat loss in dB per period.
        let open = self.kind.open_midi()[self.string];
        let stopped = ((self.note - open) / 12.0).clamp(0.0, 2.5);
        let bright = (self.bright_s + frame.centroid_mod).clamp(0.0, 1.0);
        let full_tilt = self.fullness_s - 0.5;
        let thick = 1.0 - 0.07 * (3 - self.string) as f64;
        let (tors_rho_str, lp_harm_mul, kc_str_mul, disp_str_mul, y_vert_mul) =
            self.kind.string_gauge_physics(self.string);
        self.tors_rho = tors_rho_str;
        self.lp_bridge.set_cutoff(self.fs_os, (30.0 * lp_harm_mul * f0 * (1.0 + 0.5 * frame.centroid_mod + 0.14 * dance_tilt - 0.12 * full_tilt)).clamp(100.0, 14_000.0));
        // Bow hair cushions the vertical polarization while pressing on the string, damping HF vertical chatter.
        let v_lp_scale = if !self.plucked { 1.0 - 0.35 * self.pres_env } else { 1.0 };
        self.lp_v.set_cutoff(self.fs_os, (26.0 * lp_harm_mul * f0 * (1.0 + 0.5 * frame.centroid_mod - 0.10 * full_tilt) * v_lp_scale).clamp(100.0, 12_000.0));
        let disp_c = (0.04 + 0.3 * w.falseness).clamp(-0.6, 0.6);
        self.disp_nut.set_coeff(disp_c);
        self.disp_v.set_coeff(disp_c);
        // 2nd-stage stiff-string dispersion allpass (matched across both horizontal & vertical polarizations,
        // with subtle micro-dance compensated in d_filt / d_filt_v so f0 stays locked).
        let disp2_c = (0.025 * disp_str_mul * (1.0 + 0.25 * (3 - self.string) as f64) + 0.15 * w.falseness + 0.008 * dance_tilt).clamp(-0.5, 0.5);
        self.disp_nut2.set_coeff(disp2_c);
        self.disp_v2.set_coeff(disp2_c);
        let mute_scale = 1.0 / (1.0 + 0.45 * p.sordino.clamp(0.0, 1.0));
        let full_body = 1.0 + 0.12 * full_tilt;
        let y_cross = 0.0019 * mute_scale * (1.0 + 0.16 * dance_tilt);
        self.bridge_y0 = [
            [0.0018 * mute_scale, y_cross],
            [y_cross, 0.0032 * mute_scale * full_body * y_vert_mul],
        ];
        let pizz = self.plucked;
        let finger = if stopped > 0.02 || harm_mult > 1.0 {
            vo.finger_db * 4f64.powf(0.5 - p.finger_damping.clamp(0.0, 1.0)) * if pizz { 6.0 } else { 1.0 }
        } else {
            0.0
        };
        // Let the long bass string carry through the bow lift. Stretch the
        // brushing and arm envelopes together, retaining total damping in dB.
        // A deliberate stop, pluck or bouncing stroke keeps its short release.
        let bass_lift = self.kind == InstrumentKind::Bass && !pizz
            && p.articulation == Articulation::Arco && p.bow_lift == BowLift::OffString
            && self.release_velocity <= 0.8;
        let release_tau = vo.rel_tau * if bass_lift { 1.8 } else { 1.0 };
        let mut loss_db = vo.loss_r0 * f0.sqrt() / f0 * (1.0 + 2.0 * w.dead) + finger;
        // After the stroke the string is stopped: by the resting hair, or by the
        // finger that lets go of it.
        if self.releasing {
            let on_string = p.bow_lift == BowLift::OnString || self.release_velocity > 0.8;
            self.release_age += dt;
            if pizz {
                loss_db += 250.0 / f0;
            } else if on_string {
                loss_db += 400.0 / f0;
            } else {
                // the hair still brushes the string while it leaves
                let tau = release_tau;
                loss_db += vo.hold / tau * (-self.release_age / tau).exp() / f0;
            }
        }
        self.g_b = 10f64.powf(-loss_db / 20.0);
        let d_filt = self.lp_bridge.phase_delay(self.fs_os, f0)
            + self.disp_nut.phase_delay(self.fs_os, f0)
            + self.disp_nut2.phase_delay(self.fs_os, f0);
        let d_filt_v = self.lp_v.phase_delay(self.fs_os, f0)
            + self.disp_v.phase_delay(self.fs_os, f0)
            + self.disp_v2.phase_delay(self.fs_os, f0);
        self.wolf_amt = w.wolf;
        self.target_sum += self.fs_os / f0;
        self.target_n += 1.0;
        // the softened release launches the corner late by the filter's delay
        let soft_lag = 0.2 * self.fs_os * (1.0 / self.kc.max(1.0)).atan() / (TWO_PI * f0);
        // Kirchhoff-Carrier geometric tension modulation: hard attacks/plucks raise tension briefly
        let max_kc_shift = if self.plucked { 0.0022 } else { 0.0010 };
        let tension_factor = 1.0 - (self.energy * 0.0018).min(max_kc_shift);
        self.d_t = ((self.fs_os / f0) * tension_factor - d_filt - JUNCTION_LAG - soft_lag - self.lag_trim).max(8.0);
        // Exact vertical polarization delay (+0.18% bridge-slot detuning = +3.1c) matched to
        // disp_v + disp_v2 + lp_v without horizontal junction lag offset.
        self.dv_t = ((self.fs_os / f0) * tension_factor * 0.9982 - d_filt_v).max(6.0);
        // 3rd polarization longitudinal wave speed ratio kappa_L ~ 9.8..11.4 (wound G3 -> steel E5)
        let kappa_l = match self.kind {
            InstrumentKind::Violin => match self.string.min(3) {
                0 => 9.8,
                1 => 10.4,
                2 => 10.8,
                _ => 11.4,
            },
            InstrumentKind::Viola => 10.2,
            InstrumentKind::Cello => match self.string.min(3) {
                0 => 9.0,
                1 => 9.4,
                2 => 9.8,
                _ => 10.4,
            },
            InstrumentKind::Bass => 9.2,
        };
        let d_filt_l = self.lp_l.phase_delay(self.fs_os, (f0 * kappa_l).min(0.4 * self.fs_os));
        // Half-wave inverting longitudinal delay `d_L / 2` puts the first longitudinal mode
        // cleanly at `f_L = kappa_L * f0` with natural attenuation (1/(1+g_l)) below f_L,
        // preventing low-frequency envelope comb buildup while shimmering at f_L & 3*f_L.
        self.dl_t = ((0.5 * self.fs_os / (f0 * kappa_l)) - d_filt_l).clamp(2.0, (LONG_LEN - 6) as f64);
        self.g_l = (0.82 - 0.08 * w.dead).clamp(0.65, 0.85);

        let harm_beta = if p.harmonics == HarmonicsMode::Off { 1.0 } else { 0.8 };
        // The bow keeps its distance from the bridge while the finger shortens the
        // string, so the relative bow position grows up the fingerboard (players
        // stop following at about a sixth of the sounding length).
        let rel = (2f64.powf(stopped * 1.0)).min(1.2);
        let vp = match self.player.mode {
            ExpressionMode::Manual => 0.0,
            _ => self.player.virtual_player.clamp(0.0, 1.0),
        };
        // Real violinists automatically draw the bow closer to the bridge (smaller beta)
        // on loud dynamics (expr > 0.6) and slightly toward the fingerboard on soft pp (expr < 0.35).
        let beta_comod = if vp > 0.0 && !p.manual_bowing {
            let expr = p.expression.clamp(0.0, 1.0);
            let s_loud = ((expr - 0.60) / 0.40).clamp(0.0, 1.0);
            let s_loud = s_loud * s_loud * (3.0 - 2.0 * s_loud);
            let s_soft = ((0.35 - expr) / 0.35).clamp(0.0, 1.0);
            let s_soft = s_soft * s_soft * (3.0 - 2.0 * s_soft);
            vp * (-0.018 * s_loud + 0.026 * s_soft) * rel
        } else {
            0.0
        };
        let dance_pos_scale = if self.kind == InstrumentKind::Violin && !self.section {
            0.018 + 0.013 * unsteady
        } else {
            0.015 + 0.012 * unsteady
        };
        let beta_dance = dance_pos_scale * dance_pos;
        let beta_raw = (self.bow_pos_s * rel + beta_comod + self.pos_offset + self.position_add + self.note_pos_jitter + beta_dance) * harm_beta;
        self.beta_t = beta_raw.clamp(4.2 / self.d_t, 0.40).max(0.025);

        // Bow gesture.
        let arco = !pizz;
        if self.releasing {
            // The arm decelerates with the hair still on the string, then lifts.
            let tau = release_tau * (1.5 - self.release_velocity);
            self.bow_env -= self.bow_env * (dt / tau).min(1.0);
            // Low strings take several cycles to unload. A section's high
            // lift threshold otherwise drops the hair after just one cycle.
            let lift_at = if bass_lift { vo.lift_at.min(0.62) } else { vo.lift_at };
            if self.bow_env < lift_at {
                self.lifted = true;
            }
            if self.lifted {
                let lift_time = if bass_lift { 0.04 } else { 0.012 };
                self.pres_env = (self.pres_env - dt / lift_time).max(0.0);
            }
        } else {
            self.bow_env += (1.0 - self.bow_env) * self.atk_rate;
            self.pres_env += (1.0 - self.pres_env) * (3.0 * self.atk_rate).min(1.0);
        }
        let bounce = p.bounce.clamp(0.0, 1.0).max(if p.articulation == Articulation::Spiccato { 1.0 } else { 0.0 });
        let thrown = if bounce > 0.0 {
            // The stick rebounds: contact lasts a fraction of a second at most.
            let contact = 0.060 + 0.6 * (1.0 - bounce).powi(2);
            let x = (self.age / contact).min(1.0);
            1.0 - bounce * (1.0 - (std::f64::consts::PI * x).sin().max(0.0)) * if x < 0.5 { 0.0 } else { 1.0 }
        } else {
            1.0
        };
        let dir = if self.rebow_timer > 0.0 {
            self.rebow_timer = (self.rebow_timer - dt).max(0.0);
            self.rebow_from_dir * (std::f64::consts::PI * (1.0 - self.rebow_timer / self.rebow_dur)).cos()
        } else if p.tremolo_depth > 0.02 {
            let td = p.tremolo_depth.clamp(0.0, 1.0);
            let s = self.trem_phase.sin();
            self.bow_dir * ((1.0 - td) + s * s.abs().powf(0.5) * td)
        } else {
            self.bow_dir
        };

        // Key velocity above the expression level is an accent: the bow starts at
        // the speed the strike asked for and settles onto CC11 within ~0.12 s so
        // rapid baroque diminutions and tapered endings track CC11 cleanly.
        let aw = 0.5 + 0.5 * (std::f64::consts::PI * ((self.age - 0.04) / 0.08).clamp(0.0, 1.0)).cos();
        let e_eff = p.expression + 0.45 * p.accent.clamp(0.0, 1.0) * (self.velocity - p.expression).max(0.0) * aw;
        let v_full = V_MAX * expression_to_speed(e_eff);
        let pres_dance = if !self.section {
            match self.kind {
                InstrumentKind::Violin => 0.032 * dance_tilt,
                InstrumentKind::Cello => 0.028 * dance_tilt,
                _ => 0.0,
            }
        } else {
            0.0
        };
        let pres = (self.bow_pres_s + self.pressure_offset + self.pressure_add + self.note_pres_jitter + 0.15 * unsteady * arm_f + pres_dance).clamp(0.0, 1.0);
        // Subtle baroque bow-stroke micro-envelope realism on note transitions:
        // detached strokes lean in and bloom (~55 ms), string crossings carry angular
        // pivot weight (~32 ms), and slurred finger landings add a gentle post-dip phrasing pulse.
        // All contours settle smoothly to 1.0 so long sustained notes remain undisturbed.
        let (stroke_v_mul, stroke_f_mul) = if arco && self.stroke_weight > 0.0 {
            let st = self.stroke_age;
            let sw = self.stroke_weight;
            let (vm, fm) = match self.stroke_kind {
                0 => {
                    let lean = (-st / 0.022).exp() * (1.0 - (-st / 0.004).exp());
                    let u = st / 0.055;
                    let bloom = u * (1.0 - u).exp();
                    (1.0 + 0.075 * sw * bloom, 1.0 + 0.14 * sw * lean + 0.05 * sw * bloom)
                }
                1 => {
                    let dip = (-st / 0.009).exp();
                    let u = st / 0.032;
                    let land = u * (1.0 - u).exp();
                    (1.0 - 0.07 * sw * dip + 0.055 * sw * land, 1.0 + 0.13 * sw * land)
                }
                _ => {
                    let u = st / 0.040;
                    let pulse = u * (1.0 - u).exp();
                    (1.0 + 0.04 * sw * pulse, 1.0 + 0.06 * sw * pulse)
                }
            };
            (vm.clamp(0.85, 1.15), fm.clamp(0.90, 1.22))
        } else {
            (1.0, 1.0)
        };
        // Viscoelastic bow-hair normal damping on vertical polarization `delay_v` while bowed,
        // keeping its +3.1c offset passively phase-locked (eliminating odd/even PLV alternation)
        // while allowing free vertical ring-out once the bow lifts.
        let hair_v_damp = if arco {
            (1.0 - (0.14 + 0.08 * pres) * self.pres_env).clamp(0.72, 1.0)
        } else {
            1.0
        };
        self.g_v = self.g_b * hair_v_damp;
        let pre_slip_gain = if self.pre_slip_timer > 0.0 && self.pre_slip_dur > 0.0 {
            self.pre_slip_timer = (self.pre_slip_timer - dt).max(0.0);
            let prog = 1.0 - (self.pre_slip_timer / self.pre_slip_dur).clamp(0.0, 1.0);
            // Smooth C1 Guettler pre-slip breakaway ramp (0.42 -> 1.0) with zero step discontinuity.
            let s = prog * prog * (3.0 - 2.0 * prog);
            0.42 + 0.58 * s
        } else {
            1.0
        };
        let pre_slip_catch = if self.pre_slip_timer > 0.0 { 1.6 } else { 1.0 };
        // Avoid triple-choking fresh detached note onsets (bow_env * pre_slip_gain * coast_gain);
        // during smooth cosine rebow_timer crossing, cosine dir already provides the zero-crossing.
        let coast_eff = if self.age < 0.025 || self.rebow_timer > 0.0 {
            1.0
        } else {
            frame.coast_gain
        };
        self.manual_pos_smooth += 0.06 * (p.manual_bow_pos.clamp(0.0, 1.0) - self.manual_pos_smooth);
        let manual_vel = (self.manual_pos_smooth - self.manual_pos_prev) / dt * 0.05;
        self.manual_pos_prev = self.manual_pos_smooth;
        self.vb_t = if !arco {
            0.0
        } else if p.manual_bowing {
            (manual_vel * self.bow_env).clamp(-V_MAX, V_MAX)
        } else {
            dir * v_full * self.bow_env * thrown * coast_eff * pre_slip_gain * stroke_v_mul * (1.0 + 0.05 * unsteady * arm_v) * (1.0 - self.legato_dip)
        };
        // Bald patches pass under the string as the bow travels.
        let grip = if w.bald > 0.0 {
            let patch = self.patch.next(dt, 5.0 + 60.0 * self.vb_t.abs() / V_MAX);
            (1.0 - w.bald * (0.25 + 0.75 * (patch - 0.2).max(0.0) / 0.8)).max(0.05)
        } else {
            1.0
        };
        // The player's bow hand: more than one slip per period means the string is
        // breaking into surface sound, so lean in until the Helmholtz corner is
        // alone again, then ease back.
        self.span += CTRL as f64;
        if self.span >= (4.0 * self.d_t).max(0.012 * self.fs_os) {
            let per_period = self.slips as f64 * self.d_t / self.span;
            let steady = self.bow_env > 0.6 && !self.releasing && p.tremolo_depth <= 0.02;
            let mut jitter = 0.0;
            if self.n_rel >= 3 && self.target_n > 0.0 {
                let k = (self.n_rel - 1) as f64;
                let measured = (self.last_rel - self.first_rel) / k;
                let wanted = self.target_sum / self.target_n;
                jitter = (self.iv_sq / k - measured * measured).max(0.0).sqrt() / measured;
                // ... and the left hand: the stick-slip cycle runs a fraction of a sample
                // longer than the string's round trip, more so under a heavy bow (the
                // flattening effect). Listen to the period and correct the finger.
                let max_jitter = if self.kind == InstrumentKind::Violin {
                    if self.note >= 82.0 { 0.05 } else { 0.035 }
                } else {
                    0.02
                };
                let max_trim = 0.018;
                if (measured / wanted - 1.0).abs() < 0.03 && jitter < max_jitter {
                    self.lag_trim = (self.lag_trim + 0.7 * (measured - wanted)).clamp(-max_trim * wanted - 2.0, max_trim * wanted + 2.0);
                }
            }
            if steady && pres <= 0.92 {
                if per_period > 1.25 {
                    // surface sound: lean in gently without exceeding Schelleng ceiling
                    self.force_trim = (self.force_trim * 1.10).min(1.45);
                } else if jitter > 0.025 || per_period < 0.82 {
                    // crushed, aperiodic: let up promptly
                    self.force_trim = (self.force_trim * 0.84).max(0.50);
                } else {
                    self.force_trim = 1.0 + (self.force_trim - 1.0) * 0.992;
                }
            } else if steady {
                self.force_trim = 1.0 + (self.force_trim - 1.0) * 0.95;
            }
            self.n_rel = 0;
            self.iv_sq = 0.0;
            self.target_sum = 0.0;
            self.target_n = 0.0;
            self.slips = 0;
            self.span = 0.0;
        }
        // Physical Guettler-Schelleng playability-wedge governor:
        // Keeps normal force F_b smoothly inside [F_min(beta, v_b), F_max(beta, v_b)] so
        // velocity dips, bow reversals, sul tasto/ponticello moves, and rapid 12-45 ms control
        // transitions stay in singing Helmholtz stick-slip without raucous subharmonic scratch.
        // Above bow_pressure > 0.92, smoothly releases the ceiling for deliberate scratch/crunch.
        let deliberate_crush = ((pres - 0.92) / 0.08).clamp(0.0, 1.0);
        let pres_base = 2.05 + 0.95 * deliberate_crush;
        let pres_curve = pres_base.powf(2.0 * pres - 1.0);
        let v_norm = (self.vb_t.abs() / V_MAX).clamp(0.0, 1.0);
        let beta_norm = (self.beta_t / 0.11).clamp(0.35, 3.0);
        let v_margin = 0.72 + 0.28 * (v_norm / (v_norm + 0.10));
        let beta_margin = (1.0 - 0.16 * (beta_norm - 1.0).abs().min(1.6)).clamp(0.74, 1.0);
        let kappa_ceil = (0.82 * v_margin * beta_margin).clamp(0.54, 0.82) + deliberate_crush * 0.95;
        let kappa_floor = (0.26 + 0.07 * v_norm * (beta_norm / 1.4).min(1.4)).clamp(0.26, 0.36);
        let kappa_core = KAPPA * self.force_trim * stroke_f_mul * pres_curve * (0.78 + 0.40 * frame.frog_weight);
        let kappa_knee = 0.78 * kappa_ceil;
        let kappa_hi = if kappa_core > kappa_knee {
            let span = (kappa_ceil - kappa_knee).max(0.02);
            kappa_knee + span * ((kappa_core - kappa_knee) / span).tanh()
        } else {
            kappa_core
        };
        let d_lo = kappa_hi - kappa_floor;
        let kappa_gov = kappa_floor + 0.5 * (d_lo + (d_lo * d_lo + 0.004).sqrt());
        let harm_scale = if p.harmonics == HarmonicsMode::Off { 1.0 } else { 0.55 };
        let kappa = kappa_gov * harm_scale * grip;
        let schelleng_denom = (self.beta_t * (MU_S - MU_D)).max(1e-5);
        self.fb_cap_ratio = (kappa_ceil * harm_scale * grip) / schelleng_denom;
        let raw_lead = vo.bite * 4f64.powf(p.attack.clamp(0.0, 1.0) - 0.5) * self.velocity * v_full * (1.0 - self.bow_env).powi(4);
        let lead_cap = (0.75 + 0.45 * p.attack.clamp(0.0, 1.0) + 1.40 * deliberate_crush) * v_full;
        let lead = if lead_cap > 1e-9 {
            lead_cap * (raw_lead / lead_cap).tanh()
        } else {
            0.0
        };
        self.fb_t = if arco { kappa / schelleng_denom * (self.vb_t.abs() + lead) * self.pres_env * thrown.sqrt() } else { 0.0 };
        let speed_corner = (0.78 + 0.26 * (v_full / V_MAX).clamp(0.0, 1.0).powf(0.28)).clamp(0.78, 1.04);
        let kc = vo.corner * thick * kc_str_mul * speed_corner * 4f64.powf(bright - 0.5) * (1.0 - 0.12 * stopped) * (1.0 - 0.7 * w.dead)
            * 2.75f64.powf(pres - 0.5) * (0.11 / (self.beta_t / rel)).powf(1.2) * (0.80 + 0.20 * self.bow_env)
            * (1.0 + 0.16 * dance_tilt);
        self.kc = kc.min(0.3 * self.fs_os / f0);
        self.soft_a = 1.0 - (-TWO_PI * self.kc * f0 / self.fs_os).exp();
        // Finite bow-ribbon half-width `w` in samples (~9 mm bow hair width / sounding length),
        // variance-matched for symmetric 2-pass 5-tap Gaussian ribbon `[0.04, 0.14, 0.64, 0.14, 0.04]`.
        let ribbon_frac = match self.kind {
            InstrumentKind::Violin => 0.0145,
            InstrumentKind::Viola => 0.0138,
            InstrumentKind::Cello => 0.0102,
            InstrumentKind::Bass => 0.0080,
        };
        let delta_beta = (ribbon_frac * 2f64.powf(stopped)).clamp(0.008, 0.036);
        self.ribbon_w = (0.25 * delta_beta * self.d_t).clamp(0.0, 12.0);
        // Update thermal elasto-plastic rosin bristle stiffness & thermal resistance smoothly.
        let a_soft = self.soft_a.clamp(0.01, 0.85);
        let sigma_1 = 0.15;
        let sigma_0 = (self.fs_os * a_soft * (1.0 + sigma_1) / (1.0 - a_soft)).clamp(2_000.0, 350_000.0);
        let r_th = (340.0 / (0.18 + self.fb_t)).clamp(90.0, 950.0);
        self.rosin.z *= self.rosin.sigma_0 / sigma_0;
        self.rosin.sigma_0 = sigma_0;
        self.rosin.sigma_1 = sigma_1;
        self.rosin.v_s = self.v0;
        self.rosin.r_th = r_th;
        let speed_norm = (self.vb.abs() / V_MAX).clamp(0.0, 1.0);
        let bn = self.bow_noise_s.clamp(0.0, 1.0);
        // Gentle sub-quadratic rosin-grain curve avoids 4x noise blowup when bow_noise -> 1.0.
        let bn_curve = 0.25 + 1.15 * bn + 0.35 * bn * bn;
        let frog_grit = 1.0 + 0.45 * frame.frog_weight * (0.4 + 0.6 * pres) * (1.1 - 0.7 * speed_norm);
        let tip_air = 0.75 + 0.65 * frame.bow_pos;
        let pre_slip_grit = 1.0 + 0.35 * (pre_slip_catch - 1.0);
        self.noise_amt = 0.036 * bn_curve * (1.0 + 0.75 * self.bow_catch_s * self.catch_env) * pre_slip_grit * frog_grit + 2.0 * w.hiss;
        // Linear+ speed scaling prevents bow hiss from overtaking soft pp tone.
        let slide = (self.vb.abs() / (0.7 * V_MAX)).powf(1.05);
        let hiss_scale = if !self.section {
            match self.kind {
                InstrumentKind::Violin => 2.15,
                InstrumentKind::Cello => 5.40,
                _ => 0.22,
            }
        } else {
            0.22
        };
        self.hiss_gain = hiss_scale * vo.noise * bn_curve * slide * tip_air * (1.0 + 0.85 * self.bow_catch_s * self.catch_env + 6.0 * w.hiss)
            + 0.0012 * self.bow_catch_s * self.finger_env;
        self.rock_tilt_s += 0.04 * (dance_tilt.clamp(-1.0, 1.0) - self.rock_tilt_s);
        self.v0 = V0_REL * v_full * (0.2 + 0.8 * self.bow_env) + 1e-5;
        self.tors_a = (-TWO_PI * (TORSION_CORNER * f0).min(0.2 * self.fs_os) / self.fs_os).exp();
        // Bridge force ~ Z v / beta: heavier strings push the bridge harder, and the
        // bow-position control is level-compensated (the stopped length is not).
        self.out_gain_t = 4.0 * self.beta_t / rel * self.kind.string_impedance()[self.string];
    }

    #[inline]
    fn tick_os(&mut self, p: &ViolinParams) -> f64 {
        if self.ctrl == 0 {
            self.control_tick(p);
            self.ctrl = CTRL;
        }
        self.ctrl -= 1;

        self.since_release += 1.0;
        self.clock += 1.0;
        self.d += 0.02 * (self.d_t - self.d);
        self.dv += 0.02 * (self.dv_t - self.dv);
        self.dl += 0.02 * (self.dl_t - self.dl);
        self.beta += 0.002 * (self.beta_t - self.beta);
        self.ribbon_w_cur += 0.02 * (self.ribbon_w - self.ribbon_w_cur);
        self.vb += 0.004 * (self.vb_t - self.vb);
        self.fb += 0.004 * (self.fb_t - self.fb);
        self.out_gain += 0.002 * (self.out_gain_t - self.out_gain);

        let db = (self.d * self.beta).max(4.0);
        let dn = (self.d - db).max(4.0);
        let max_w = (0.5 * (db - 4.0)).min(0.5 * (dn - 4.0)).clamp(0.0, 12.0);
        let w = self.ribbon_w_cur.min(max_w);

        // Read horizontal waves `2*(w + 1)` samples early (always >= 2.0 for strictly causal
        // cubic Lagrange read) so matched 3-tap ribbon readback `(1 + j*w)` + outgoing writeback
        // `(1 + (2 - j)*w)` preserves exact round-trip `db + dn == d` for all 3 taps with zero
        // co-propagating `d ± w` echo corners.
        let raw_b = self.delay_b.read_cubic((db - 2.0 * w - 2.0).max(2.0));
        let raw_n = self.delay_n.read_cubic((dn - 2.0 * w - 2.0).max(2.0));

        // Coupled orthogonal (vertical) string polarization with matched 2-stage dispersion
        // (`disp_v` + `disp_v2`) and bow-hair-damped loop gain `g_v`.
        let raw_v = self.delay_v.read_cubic(self.dv.max(6.0));
        let v_z_plus = -self.disp_v2.process(self.disp_v.process(self.lp_v.process(raw_v)));

        // 6-FLOP analytic 2x2 bridge admittance scatterer coupling horizontal & vertical waves,
        // with continuous passive two-way wolf/B1+ body resonance and coupled 2-axis Bridge-Foot
        // Rocking Hill admittance (soundpost asymmetry eps_sp).
        let base_bridge_load = if self.kind == InstrumentKind::Cello && !self.section { 0.052 } else { 0.045 };
        let bridge_load = base_bridge_load + 0.45 * self.wolf_amt;
        let wolf_vel = bridge_load * self.wolf.process(raw_b);
        let eps_sp = (0.24 + 0.08 * self.rock_tilt_s).clamp(0.14, 0.34);
        let u_rock = 0.78 * raw_b + eps_sp * v_z_plus;
        let v_rock_lo = self.bridge_rock_lo.process(u_rock);
        let v_island_hi = self.bridge_island_hi.process(raw_b - 0.35 * v_z_plus);
        let bh_damp = if !self.section {
            match self.kind {
                InstrumentKind::Violin => 0.048,
                InstrumentKind::Cello => 0.042,
                _ => 0.025,
            }
        } else {
            0.025
        };
        let (v_minus, f_bridge) = bridge_scatter_2x2(
            [raw_b, v_z_plus],
            [wolf_vel + bh_damp * v_rock_lo, 0.15 * wolf_vel + bh_damp * eps_sp * v_rock_lo],
            self.bridge_y0,
            [1.0, 1.0],
        );
        let vb_early = self.g_b * self.lp_bridge.process(v_minus[0]);
        let vn_early = -self.disp_nut2.process(self.disp_nut.process(raw_n));
        let v_z_out = (self.g_v * v_minus[1]).clamp(-8.0, 8.0);
        self.delay_v.write(v_z_out);
        self.vert_energy = self.vert_energy * 0.9994 + v_z_out.abs() * 0.0006;

        // 5-tap causal lateral-compliance bow ribbon (`[0.04, 0.14, 0.64, 0.14, 0.04]`)
        // spanning `[db - w .. db + w]` with step `dw = 0.5 * w` (total width `4*dw = 2*w`).
        // Symmetric 5-tap spatial filtering before and after the unified thermal elasto-plastic
        // rosin core smooths high-order slip discontinuities without asynchronous multi-tap
        // subharmonic splitting, while preserving exact round-trip delay `2 + 2*w`.
        let dw = 0.5 * w;
        self.ribbon_pos = (self.ribbon_pos + 1) & RIBBON_MASK;
        self.vb_ribbon[self.ribbon_pos] = vb_early;
        self.vn_ribbon[self.ribbon_pos] = vn_early;
        let mut vb_avg = 0.0;
        let mut vn_avg = 0.0;
        for j in 0..RIBBON_TAPS {
            let wj = RIBBON_WEIGHTS[j];
            vb_avg += wj * read_ribbon(&self.vb_ribbon, self.ribbon_pos, 1.0 + (j as f64) * dw);
            vn_avg += wj * read_ribbon(&self.vn_ribbon, self.ribbon_pos, 1.0 + ((RIBBON_TAPS - 1 - j) as f64) * dw);
        }

        // Torsion: part of the surface motion is the string rolling under the
        // hair. Below the first torsional resonance the twist is a spring, above
        // it the torsional wave is absorbed: a one-pole highpass admittance.
        let n = self.friction_hp.process(self.noise_lp.process(self.noise.next()));
        let (rho, a) = (self.tors_rho, self.tors_a);
        let m = a * (self.tors_y - self.tors_x);
        let g = 1.0 + rho * a;
        // Instantaneous Schelleng ceiling tracks |vb| smoothly across onsets, bow reversals,
        // detached direction turn-arounds (vb * vb_t < 0), and sustain speed dips so
        // slewed fb never overshoots F_max into period-2 subharmonic scratch.
        let crossing_zero = self.rebow_timer > 0.0 || (self.vb * self.vb_t < 0.0);
        let fb_eff = if crossing_zero {
            let fb_v_cap = self.fb_cap_ratio * (self.vb.abs() + 0.002 * V_MAX) * self.pres_env;
            self.fb.min(fb_v_cap)
        } else if self.bow_env > 0.45 {
            let fb_v_cap = self.fb_cap_ratio * (self.vb.abs() + 0.006 * V_MAX) * self.pres_env;
            self.fb.min(fb_v_cap)
        } else {
            self.fb
        };
        let f_center = if fb_eff > 1e-7 {
            let v_in = vb_avg + vn_avg + rho * m;
            let mu_s = self.rosin.mu_s;
            let mu_d = self.rosin.mu_thermal().min(mu_s - 0.05);
            let mut f_tgt = self.solve_bow_junction(v_in, self.vb, g * fb_eff, mu_s, mu_d) / g;
            // Rosin: the friction force is rough only while the hair slides.
            // Tight micro-roughness bound on healthy hair keeps Helmholtz lock silky;
            // worn hair (wear.hiss) widens safely up to [0.35, 1.65] without flipping sign.
            if !self.tap_sticking {
                let grit_lim = 0.28 + 0.37 * self.wear.hiss.clamp(0.0, 1.0);
                f_tgt *= (1.0 + self.noise_amt * n).clamp(1.0 - grit_lim, 1.0 + grit_lim);
            }
            // Hot-hair advection cooling rate (~hair-side heat partition * |v_b| / w_ribbon):
            // faster bow strokes bring fresh cool rosin into the ribbon, gently cooling the
            // slow 11–75 ms thermal poles while leaving the 0.18 ms flash pole crisp.
            let w_ribbon_rel = match self.kind {
                InstrumentKind::Violin => 1.0,
                InstrumentKind::Viola => 1.09,
                InstrumentKind::Cello => 1.24,
                InstrumentKind::Bass => 1.44,
            };
            let adv_rate = 3.0 * (self.vb.abs() / V_MAX) / w_ribbon_rel;
            let f_j = self.rosin.step_wave_coupled(
                self.vb - v_in,
                g,
                fb_eff,
                f_tgt,
                self.soft_a,
                self.tap_sticking,
                adv_rate,
            );
            self.sticking = self.tap_sticking;
            f_j
        } else {
            self.sticking = false;
            self.tap_sticking = false;
            self.rosin.cool_idle();
            0.0
        };
        self.f_ribbon[self.ribbon_pos] = f_center;
        // Matched 5-tap outgoing ribbon writeback: symmetric kernel preserves exact group
        // delay `1 + 2*dw = 1 + w`, so total ribbon delay `2 + 2*w` matches `vb_pass` / `vn_pass`.
        let mut f_out = 0.0;
        for j in 0..RIBBON_TAPS {
            f_out += RIBBON_WEIGHTS[j] * read_ribbon(&self.f_ribbon, self.ribbon_pos, 1.0 + (j as f64) * dw);
        }
        let f_b_out = f_out;
        let f_n_out = f_out;
        let vb_pass = read_ribbon(&self.vb_ribbon, self.ribbon_pos, 2.0 + 4.0 * dw);
        let vn_pass = read_ribbon(&self.vn_ribbon, self.ribbon_pos, 2.0 + 4.0 * dw);

        self.f_soft = f_center;
        self.tors_y = a * f_center + m;
        self.tors_x = f_center;
        let mut f_imp = 0.0;
        if self.strike != 0.0 {
            // Col legno: the stick hits the string and rebounds within a millisecond.
            // (negative: the string slaps the fingerboard after a hard pluck).
            let s = self.strike;
            let burst = self.tick_lp.process(n * 6.0);
            if s > 0.0 {
                let ph = 1.0 - s;
                f_imp += 0.5 * self.velocity * (std::f64::consts::PI * ph).sin() * (1.0 + burst);
                self.strike = (s - 1.0 / (0.0011 * self.fs_os)).max(0.0);
            } else {
                f_imp += 0.25 * s.abs().min(1.0) * burst;
                self.strike = (s + 1.0 / (0.004 * self.fs_os)).min(0.0);
            }
        }
        if self.thump_env > 1e-6 {
            self.thump_phase += TWO_PI * 165.0 / self.fs_os;
            if self.thump_phase >= TWO_PI {
                self.thump_phase -= TWO_PI;
            }
            let tap = self.thump_env * (self.thump_phase.sin() + 0.35 * self.tick_lp.process(n));
            f_imp += tap;
            self.thump_env *= (-1.0 / (0.009 * self.fs_os)).exp();
        }
        self.delay_b.write((vn_pass + f_b_out + f_imp).clamp(-8.0, 8.0));
        self.delay_n.write((vb_pass + f_n_out + f_imp).clamp(-8.0, 8.0));

        // 3rd polarization Kirchhoff-Carrier longitudinal waveguide (half-wave inverting resonator):
        // Instantaneous transverse slope energy E_slope ~ v_y^2 + v_z^2 drives axial compression
        // waves through a strictly energy-passive bounded SAV nonlinearity (zero DC, zero blowup).
        // High-pass DC removal (`long_dc_a` ~ 1.4 kHz) ensures longitudinal phantom partials radiate
        // purely in the brilliance/shimmer band (~2-10 kHz) without muddying fundamental HNR.
        let e_slope = raw_b * raw_b + v_z_plus * v_z_plus;
        let e_sat = 0.35;
        let s_bounded = e_slope / (1.0 + e_slope / e_sat);
        self.long_dc = self.long_dc_a * self.long_dc + (1.0 - self.long_dc_a) * s_bounded;
        let s_ac = s_bounded - self.long_dc;
        let raw_l = read_long(&self.delay_l, self.long_pos, self.dl);
        let v_l_ret = -self.g_l * self.lp_l.process(raw_l);
        let v_l_next = (v_l_ret + 0.35 * s_ac).clamp(-1.5, 1.5);
        self.long_pos = (self.long_pos + 1) & LONG_MASK;
        self.delay_l[self.long_pos] = v_l_next;
        self.long_energy = self.long_energy * 0.9994 + v_l_ret.abs() * 0.0006;

        // Dual-polarization + longitudinal + bridge-foot rocking radiation (horizontal rocking +
        // vertical top-plate pumping + upper bridge-hill flank + longitudinal KC partials) + hiss.
        let rock_rad = if self.kind == InstrumentKind::Violin && !self.section {
            (0.068 + 0.034 * self.rock_tilt_s) * v_island_hi
        } else {
            0.0
        };
        let bridge_force = 0.5 * f_bridge[0] + 0.25 * (0.5 * f_bridge[1]) + rock_rad + LONG_COUPLE_GAIN * v_l_ret;
        let hiss_raw = self.hiss_hp.process(self.hiss_rng.next_bipolar());
        let hiss = self.hiss_gain * self.hiss_lp2.process(self.hiss_lp.process(hiss_raw));
        let out = (bridge_force + hiss) * self.out_gain;
        self.energy = self.energy * 0.9994 + out.abs() * 0.0006;
        if (self.releasing || self.plucked) && self.age > 0.1 && self.pres_env <= 0.0 && self.energy < 1e-6 {
            self.active = false;
        }
        out
    }

    /// Closed-form McIntyre-Schumacher-Woodhouse junction for the 5-tap spatially
    /// averaged bow ribbon with thermal sliding friction `mu_d(T)` and stick-slip hysteresis.
    /// Returns `f = v - v_h = F / 2Z`.
    #[inline]
    fn solve_bow_junction(&mut self, v_h: f64, v_bow: f64, f_b: f64, mu_s: f64, mu_d: f64) -> f64 {
        let v0 = self.v0;
        let d = v_bow - v_h;
        let f_static = mu_s * f_b;
        let d_prev = self.tap_d_prev;
        self.tap_d_prev = d;
        self.d_prev = d;
        let slip = |d: f64| -> Option<f64> {
            let d_eff = d.abs();
            let b_term = d_eff - mu_d * f_b - v0;
            let disc = b_term * b_term + 4.0 * (d_eff - f_static) * v0;
            if disc < 0.0 {
                return None;
            }
            let s = 0.5 * (b_term + disc.sqrt());
            (s > 1e-9).then_some(if d >= 0.0 { d - s } else { d + s })
        };
        if self.tap_sticking {
            if d.abs() <= f_static {
                return d;
            }
            self.tap_sticking = false;
            // chatter right after a capture is not a second slip
            let al = ((f_static - d_prev.abs()) / (d.abs() - d_prev.abs()).max(1e-12)).clamp(0.0, 1.0);
            if self.since_release > 0.2 * self.d {
                self.slips += 1;
                let t = self.clock + al;
                if self.n_rel == 0 {
                    self.first_rel = t;
                } else {
                    let iv = t - self.last_rel;
                    self.iv_sq += iv * iv;
                }
                self.last_rel = t;
                self.n_rel += 1;
            }
            self.since_release = 0.0;
            self.tap_slip_sign = if d >= 0.0 { -1.0 } else { 1.0 };
            self.slip_sign = self.tap_slip_sign;
            // The release happened between two samples: launch a fractional step,
            // or the period locks to the sample grid.
            let fs = slip(d).unwrap_or(d.signum() * f_static);
            return al * d.signum() * f_static + (1.0 - al) * fs;
        }
        let d_mag = -self.tap_slip_sign * d;
        if d_mag <= mu_d * f_b * 0.98 {
            if d.abs() <= f_static {
                self.tap_sticking = true;
                return d;
            }
            self.tap_slip_sign = if d >= 0.0 { -1.0 } else { 1.0 };
            self.slip_sign = self.tap_slip_sign;
        }
        match slip(d) {
            Some(f) => f,
            None => {
                self.tap_sticking = true;
                d.clamp(-f_static, f_static)
            }
        }
    }
}

#[cfg(test)]
mod bow_transition_tests {
    use super::*;

    #[test]
    fn slur_arrives_on_time_and_turns_from_the_current_finger_position() {
        let p = ViolinParams { portamento_ms: 40.0, ..ViolinParams::default() };
        for fs in [44100., 48000., 96000.] {
            let mut s = BowedString::new(InstrumentKind::Violin, fs, 32);
            s.note_on(70., 0.7, &p, 0);
            for _ in 0..(fs * 0.2) as usize {
                s.process_sample(&p);
            }
            s.glide_to(74., &p);
            for _ in 0..(fs * 0.020) as usize {
                s.process_sample(&p);
            }
            assert!((s.note - 72.).abs() < 0.06);
            let turn = s.note;
            s.glide_to(69., &p);
            assert_eq!(s.note, turn);
            for _ in 0..(fs * 0.041) as usize {
                let before = s.note;
                assert!(s.process_sample(&p).is_finite());
                assert!(s.note <= before && s.note >= 69.);
            }
            assert_eq!(s.note, 69.);
        }
    }

    #[test]
    fn bass_lift_carries_bow_speed_but_a_stopped_bow_damps_promptly() {
        let decay = |lift| {
            let p = ViolinParams { bow_lift: lift, ..Default::default() };
            let mut s = BowedString::new(InstrumentKind::Bass, 48000., 31);
            s.note_on(38., 0.7, &p, 0);
            for _ in 0..12000 { s.process_sample(&p); }
            let initial = s.bow_env;
            s.note_off();
            for _ in 0..3360 { s.process_sample(&p); }
            s.bow_env / initial
        };
        assert!(decay(BowLift::OffString) > 0.50);
        assert!(decay(BowLift::OnString) < 0.42);
    }

    #[test]
    fn bass_section_eases_contact_over_several_string_periods() {
        let p = ViolinParams::default();
        let mut s = BowedString::new(InstrumentKind::Bass, 48000., 31);
        s.set_section(true);
        s.note_on(33., 0.7, &p, 0);
        for _ in 0..24000 { s.process_sample(&p); }
        s.note_off();
        for _ in 0..3600 { s.process_sample(&p); }
        assert!(s.pres_env > 0.1 && s.pres_env < 0.9);
        for _ in 0..2400 { s.process_sample(&p); }
        assert_eq!(s.pres_env, 0.0);
    }

    #[test]
    fn only_an_unfinished_bow_stroke_can_join_across_a_key_up() {
        let p = ViolinParams::default();
        let mut s = BowedString::new(InstrumentKind::Violin, 48000., 31);
        s.note_on(70., 0.7, &p, 0);
        for _ in 0..12000 {
            s.process_sample(&p);
        }
        s.note_off();
        assert_eq!(s.rejoin(70., &p), None);
        assert_eq!(s.rejoin(72., &p), Some(70));
        s.note_off_velocity(1.);
        assert_eq!(s.rejoin(72., &p), None);
        s.note_off();
        for _ in 0..960 {
            s.process_sample(&p);
        }
        assert_eq!(s.rejoin(72., &p), None);
        s.note_on(72., 0.7, &p, 480);
        assert_eq!(s.start_delay, 0, "do not blank the ringing tail");
    }

    #[test]
    fn player_state_auto_reverses_bow_with_coast_and_modulates_rosin_noise() {
        let p = ViolinParams::default();
        let mut s = BowedString::new(InstrumentKind::Violin, 48000., 77);
        s.note_on(69., 0.8, &p, 0);
        let init_dir = s.bow_direction();
        let mut reversed = false;
        let mut saw_coast = false;
        for _ in 0..144_000 {
            let out = s.process_sample(&p);
            assert!(out.is_finite());
            if s.bow_direction() != init_dir {
                reversed = true;
            }
            if s.player_frame.coast_gain < 0.99 {
                saw_coast = true;
            }
        }
        assert!(reversed, "BowArmState should auto-reverse during a long stroke");
        assert!(saw_coast, "BowArmState should trigger zero-crossing coast on reversal");

        // Compare gesture-coupled rosin noise: slow + heavy near frog vs fast + light near tip
        let mut slow_frog = ViolinParams::default();
        slow_frog.expression = 0.25;
        slow_frog.bow_pressure = 0.85;
        s.player.bow_arm.pos = 0.05;
        s.control_tick(&slow_frog);
        let frog_noise = s.noise_amt;

        let mut fast_tip = ViolinParams::default();
        fast_tip.expression = 0.95;
        fast_tip.bow_pressure = 0.25;
        s.player.bow_arm.pos = 0.95;
        s.vb = V_MAX * 0.9;
        s.control_tick(&fast_tip);
        let tip_noise = s.noise_amt;
        let tip_hiss = s.hiss_gain;

        s.player.bow_arm.pos = 0.05;
        s.control_tick(&fast_tip);
        let frog_hiss = s.hiss_gain;

        assert!(frog_noise > tip_noise, "slow+heavy near frog should have more rosin grit: {frog_noise} vs {tip_noise}");
        assert!(tip_hiss > frog_hiss, "fast stroke near tip should be airier: {tip_hiss} vs {frog_hiss}");
    }

    #[test]
    fn pre_phonation_thump_and_preslip_catch_on_detached_starts() {
        let p = ViolinParams::default();
        let mut s = BowedString::new(InstrumentKind::Violin, 48000., 19);
        s.note_on(69., 0.7, &p, 0);
        assert!(s.pre_slip_dur >= 0.005 && s.pre_slip_dur <= 0.020);
        assert!(s.preslip_bite_dur >= 0.012 && s.preslip_bite_dur <= 0.020);
        assert!(s.thump_env > 0.0);

        s.note_on_crossing(76., 0.7, &p, 0);
        assert_eq!(s.pre_slip_timer, 0.0);
        assert_eq!(s.preslip_bite_dur, 0.0);
        assert_eq!(s.thump_env, 0.0);
    }

    #[test]
    fn repeated_identical_notes_have_deterministic_attack_variance() {
        let p = ViolinParams::default();
        let mut a = BowedString::new(InstrumentKind::Violin, 48000., 101);
        let mut b = BowedString::new(InstrumentKind::Violin, 48000., 101);

        let mut buf_a1 = [0.0; 2400];
        let mut buf_b1 = [0.0; 2400];
        a.note_on(69., 0.75, &p, 0);
        b.note_on(69., 0.75, &p, 0);
        for i in 0..2400 {
            buf_a1[i] = a.process_sample(&p);
            buf_b1[i] = b.process_sample(&p);
        }
        assert_eq!(buf_a1, buf_b1, "same seed must be bit-identical");

        a.kill();
        let mut buf_a2 = [0.0; 2400];
        a.note_on(69., 0.75, &p, 0);
        for i in 0..2400 {
            buf_a2[i] = a.process_sample(&p);
            assert!(buf_a2[i].is_finite());
        }
        let max_diff = buf_a1.iter().zip(buf_a2.iter()).map(|(x, y)| (x - y).abs()).fold(0.0, f64::max);
        assert!(max_diff > 1e-5, "repeated identical notes should have subtle attack variance, got {max_diff}");
    }

    #[test]
    fn solo_violin_voicing_warms_a0_trims_500hz_boxiness_and_tames_8khz() {
        let fs = 48_000.0;
        let measure_db = |freq_hz: f64| -> f64 {
            let mut s = BowedString::new(InstrumentKind::Violin, fs, 7);
            let n = 4800;
            let skip = 1200;
            let mut in_sq = 0.0;
            let mut out_sq = 0.0;
            for i in 0..n {
                let x = (TWO_PI * freq_hz * i as f64 / fs).sin();
                let y = s.voicing_air.process(s.voicing_box.process(s.voicing_a0.process(x)));
                if i >= skip {
                    in_sq += x * x;
                    out_sq += y * y;
                }
            }
            10.0 * (out_sq / in_sq).log10()
        };

        let db_270 = measure_db(270.0);
        let db_403 = measure_db(403.0);
        let db_520 = measure_db(520.0);
        let db_1286 = measure_db(1286.0);
        let db_2160 = measure_db(2160.0);
        let db_8000 = measure_db(8000.0);

        assert!(db_270 > 2.5 && db_270 < 4.5, "A0 (~270 Hz) should be warmed: {db_270:.2} dB");
        assert!(db_403.abs() < 1.2, "403 Hz formant should be preserved: {db_403:.2} dB");
        assert!(db_520 < -2.2 && db_520 > -4.0, "500 Hz boxiness should be trimmed: {db_520:.2} dB");
        assert!(db_1286.abs() < 0.7, "1286 Hz formant should stay neutral: {db_1286:.2} dB");
        assert!(db_2160.abs() < 0.7, "2160 Hz formant should stay neutral: {db_2160:.2} dB");
        assert!(db_8000 < -1.4 && db_8000 > -3.5, "8 kHz scratchiness should be tamed: {db_8000:.2} dB");
    }

    #[test]
    fn external_pitch_bend_suppresses_autonomous_vibrato_bloom() {
        let fs = 48_000.0;
        let mut p_static = ViolinParams::default();
        p_static.pitch_bend = 0.0;
        let mut s_static = BowedString::new(InstrumentKind::Violin, fs, 42);
        s_static.note_on(69.0, 0.8, &p_static, 0);

        let mut p_driven = ViolinParams::default();
        let mut s_driven = BowedString::new(InstrumentKind::Violin, fs, 42);
        s_driven.note_on(69.0, 0.8, &p_driven, 0);

        // Drive 5.5 Hz external pitch-bend vibrato (±0.18 st) for 0.8 s so VibratoBloom opens up.
        let total = (fs * 0.8) as usize;
        let mut min_env_after_bloom = 1.0_f64;
        for i in 0..total {
            let t = i as f64 / fs;
            p_driven.pitch_bend = 0.18 * (TWO_PI * 5.5 * t).sin();
            let y0 = s_static.process_sample(&p_static);
            let y1 = s_driven.process_sample(&p_driven);
            assert!(y0.is_finite() && y1.is_finite());
            if t > 0.35 {
                min_env_after_bloom = min_env_after_bloom.min(s_driven.ext_bend_env);
            }
        }
        assert_eq!(s_static.ext_bend_env, 0.0, "no external bend should keep full autonomous vibrato");
        assert!(
            min_env_after_bloom > 0.75,
            "active external vibrato should hold suppression across zero crossings, min env = {min_env_after_bloom:.3}"
        );
    }

    #[test]
    fn thermal_rosin_warms_under_bowing_and_dual_polarization_transfers_energy() {
        // 1. Direct verification of bridge_scatter_2x2 passivity & cross-polarization coupling
        let y0 = [[0.0018, 0.0019], [0.0019, 0.0032]];
        let zs = [1.0, 1.0];
        let (v_minus, f_bridge) = bridge_scatter_2x2([1.0, 0.0], [0.0, 0.0], y0, zs);
        assert!(v_minus[0].is_finite() && v_minus[1].is_finite());
        assert!(v_minus[1].abs() > 1e-4, "off-diagonal bridge admittance must couple horizontal -> vertical: {:?}", v_minus);
        let e_out = v_minus[0] * v_minus[0] + v_minus[1] * v_minus[1];
        assert!(e_out < 1.0, "passive 2x2 bridge scatterer must not amplify energy: e_out={e_out}");
        assert!(f_bridge[0] > 1.9 && f_bridge[1].abs() > 1e-4);

        // 2. Direct verification of ThermalElastoPlasticRosin pre-sliding + thermal softening
        let mut r = ThermalElastoPlasticRosin::new(96_000.0);
        let mu_cold = r.mu_thermal();
        let dt = 1.0 / 96_000.0;
        // Small elastic pre-sliding deflection stays below breakaway
        let f_pre = r.step(dt, 0.01, 1.5);
        assert!(f_pre.is_finite() && r.z.abs() > 0.0);
        // Sustained slip heats rosin film across T_g and softens mu_th(T)
        for _ in 0..800 {
            let _ = r.step(dt, 0.9, 1.5);
        }
        assert!(r.temp > r.t_amb + 10.0, "friction work must warm rosin film: temp={:.2}", r.temp);
        assert!(r.mu_thermal() < mu_cold, "warmed rosin must soften mu_th: cold={mu_cold:.3}, warm={:.3}", r.mu_thermal());

        // 3. Full BowedString integration: verify thermal rosin warming + vertical polarization buildup
        //    + cooling after bow lift + finite bounded output across violin, viola, cello, and bass.
        let p = ViolinParams::default();
        let mut s = BowedString::new(InstrumentKind::Violin, 48_000.0, 77);
        s.note_on(69.0, 0.85, &p, 0);
        let t_init = s.rosin.temp;
        let mut peak_temp = t_init;
        let mut peak_vert = 0.0_f64;
        let mut peak_out = 0.0_f64;
        for _ in 0..24_000 {
            let y = s.process_sample(&p);
            assert!(y.is_finite(), "bowed output must stay finite");
            peak_out = peak_out.max(y.abs());
            peak_temp = peak_temp.max(s.rosin.temp);
            peak_vert = peak_vert.max(s.vert_energy);
        }
        assert!(peak_out > 0.05, "violin must speak robustly: peak_out={peak_out:.4}");
        assert!(
            peak_temp > t_init + 8.0,
            "bowing must warm rosin film above ambient: init={t_init:.2} C, peak={peak_temp:.2} C"
        );
        assert!(
            peak_vert > 1e-3,
            "2x2 bridge scatterer must transfer horizontal bow energy to vertical polarization: peak_vert={peak_vert:.5}"
        );
        assert!(s.ribbon_w > 0.2, "3-tap finite bow-ribbon half-width should be active: w={:.3}", s.ribbon_w);

        // After note-off, rosin film cools back toward ambient while vertical polarization rings out cleanly
        s.note_off();
        for _ in 0..12_000 {
            let y = s.process_sample(&p);
            assert!(y.is_finite());
        }
        assert!(
            s.rosin.temp < peak_temp - 4.0,
            "rosin film should cool back toward ambient after lift: peak={peak_temp:.2}, after={:.2}",
            s.rosin.temp
        );
        assert!(
            s.long_energy < 0.05,
            "3rd-polarization longitudinal waveguide must decay passively after lift: {}",
            s.long_energy
        );

        // 4. Verify all four string families speak cleanly across pp/ff with louder bowing
        //    producing higher rosin film temperature and bounded, finite output through bow reversals.
        for (kind, midi) in [
            (InstrumentKind::Violin, 69.0),
            (InstrumentKind::Viola, 48.0),
            (InstrumentKind::Cello, 36.0),
            (InstrumentKind::Bass, 28.0),
        ] {
            let mut p_pp = ViolinParams::default();
            p_pp.expression = 0.35;
            let mut s_pp = BowedString::new(kind, 48_000.0, 55);
            s_pp.note_on(midi, 0.45, &p_pp, 0);
            let mut peak_pp = 0.0_f64;
            let mut t_pp = 0.0_f64;
            for _ in 0..16_000 {
                let y = s_pp.process_sample(&p_pp);
                assert!(y.is_finite());
                peak_pp = peak_pp.max(y.abs());
                t_pp = t_pp.max(s_pp.rosin.temp);
            }

            let mut p_ff = ViolinParams::default();
            p_ff.expression = 0.95;
            let mut s_ff = BowedString::new(kind, 48_000.0, 55);
            s_ff.note_on(midi, 0.95, &p_ff, 0);
            let mut peak_ff = 0.0_f64;
            let mut t_ff = 0.0_f64;
            for i in 0..16_000 {
                if i == 10_000 {
                    s_ff.rebow();
                }
                let y = s_ff.process_sample(&p_ff);
                assert!(y.is_finite());
                peak_ff = peak_ff.max(y.abs());
                t_ff = t_ff.max(s_ff.rosin.temp);
            }
            assert!(peak_pp > 0.005, "{kind:?} pp failed to speak: {peak_pp}");
            assert!(peak_ff > peak_pp, "{kind:?} ff should be louder than pp: {peak_ff} vs {peak_pp}");
            assert!(t_ff > t_pp, "{kind:?} ff should warm rosin hotter than pp: {t_ff:.2} vs {t_pp:.2}");
            assert!(s_ff.vert_energy > 1e-4, "{kind:?} vertical polarization should be active: {}", s_ff.vert_energy);
        }
    }

    #[test]
    fn helmholtz_lock_stays_clean_without_subharmonics_on_fast_passages() {
        // 1. Verify step_wave_coupled tracks exact torsion-coupled sticking force f_target = d / g
        let mut r = ThermalElastoPlasticRosin::new(96_000.0);
        let g = 1.36;
        let d = 0.68;
        let f_tgt = d / g; // 0.50
        let mut f_ep = 0.0;
        for _ in 0..64 {
            f_ep = r.step_wave_coupled(d, g, 1.5, f_tgt, 0.35, true, 0.0);
        }
        assert!(
            (f_ep - f_tgt).abs() < 1e-4,
            "sticking must lock to torsion-coupled f_target = d/g ({f_tgt:.4}), got {f_ep:.4}"
        );
        assert!(
            (d - g * f_ep).abs() < 1e-3,
            "residual sticking slip velocity d - g*f_ep must vanish, got {:.6}",
            d - g * f_ep
        );

        // 2. Fast Bach-style 16th-note passage: verify strong fundamental vs f0/2 subharmonic
        //    and zero sample-to-sample crackle spikes.
        let fs = 48_000.0;
        let p = ViolinParams::default();
        let mut s = BowedString::new(InstrumentKind::Violin, fs, 91);
        let notes = [62.0, 64.0, 65.0, 67.0, 69.0, 70.0, 76.0, 67.0];
        let seg_len = (fs * 0.18) as usize;
        let skip = (fs * 0.05) as usize;
        for (idx, &midi) in notes.iter().enumerate() {
            if idx == 0 {
                s.note_on(midi, 0.82, &p, 0);
            } else {
                s.glide_to(midi, &p);
            }
            let f0 = midi_to_hz(midi);
            let mut c_f0 = 0.0;
            let mut s_f0 = 0.0;
            let mut c_sub = 0.0;
            let mut s_sub = 0.0;
            let mut prev2 = 0.0;
            let mut prev1 = 0.0;
            let mut max_d2 = 0.0_f64;
            for i in 0..seg_len {
                let y = s.process_sample(&p);
                assert!(y.is_finite());
                if i >= 2 {
                    max_d2 = max_d2.max((y - 2.0 * prev1 + prev2).abs());
                }
                prev2 = prev1;
                prev1 = y;
                if i >= skip {
                    let t = i as f64 / fs;
                    let ph0 = TWO_PI * f0 * t;
                    let phs = TWO_PI * (0.5 * f0) * t;
                    c_f0 += y * ph0.cos();
                    s_f0 += y * ph0.sin();
                    c_sub += y * phs.cos();
                    s_sub += y * phs.sin();
                }
            }
            let mag_f0 = (c_f0 * c_f0 + s_f0 * s_f0).sqrt();
            let mag_sub = (c_sub * c_sub + s_sub * s_sub).sqrt();
            let ratio_db = 20.0 * ((mag_f0 + 1e-12) / (mag_sub + 1e-12)).log10();
            assert!(
                ratio_db > 15.0,
                "note MIDI {midi} must lock cleanly to f0 without f0/2 subharmonic scratch: f0/sub = {ratio_db:.1} dB"
            );
            assert!(max_d2 < 0.25, "note MIDI {midi} had crackle spike: max_d2={max_d2:.4}");
        }

        // 3. Extreme bow_noise + worn rosin hiss must remain strictly passive & bounded (clamped [0.35, 1.65])
        let mut p_noisy = ViolinParams::default();
        p_noisy.bow_noise = 1.0;
        p_noisy.bow_catch = 1.0;
        let mut s_noisy = BowedString::new(InstrumentKind::Violin, fs, 99);
        s_noisy.set_wear(StringWear { hiss: 1.0, ..StringWear::default() });
        s_noisy.note_on(69.0, 0.95, &p_noisy, 0);
        for _ in 0..12_000 {
            let y = s_noisy.process_sample(&p_noisy);
            assert!(y.is_finite() && y.abs() < 10.0, "high bow_noise must stay passive & bounded: y={y}");
        }
    }

    #[test]
    fn bow_reversal_wood_impulse_and_beta_comodulation_work() {
        let fs = 48_000.0;
        // 1. Detached accented attack triggers both bridge-wood thud & pre-slip rosin bite;
        //    legato crossing stays clean without them.
        let p = ViolinParams { expression: 0.72, accent: 0.85, ..ViolinParams::default() };
        let mut s = BowedString::new(InstrumentKind::Violin, fs, 41);
        s.note_on(69.0, 0.95, &p, 0);
        assert!(s.wood_thud_dur > 0.0 && s.wood_thud_amp > 0.0, "detached attack should arm bridge-wood thud");
        assert!(s.preslip_bite_dur > 0.0 && s.preslip_bite_amp > 0.0, "detached attack should arm pre-slip bite");

        // Let attack impulses finish, then verify BowArmState reversal triggers bridge-wood thud + preslip bite
        for _ in 0..2400 {
            assert!(s.process_sample(&p).is_finite());
        }
        assert_eq!(s.wood_thud_dur, 0.0);
        assert_eq!(s.preslip_bite_dur, 0.0);

        let init_dir = s.bow_direction();
        let mut saw_reversal_thud = false;
        let mut saw_reversal_bite = false;
        for _ in 0..144_000 {
            let y = s.process_sample(&p);
            assert!(y.is_finite());
            if s.bow_direction() != init_dir {
                if s.wood_thud_dur > 0.0 && s.wood_thud_amp > 0.0 {
                    saw_reversal_thud = true;
                }
                if s.preslip_bite_dur > 0.0 && s.preslip_bite_amp > 0.0 {
                    saw_reversal_bite = true;
                }
                if saw_reversal_thud && saw_reversal_bite {
                    break;
                }
            }
        }
        assert!(saw_reversal_thud, "BowArmState direction reversal must trigger bridge-wood thud");
        assert!(saw_reversal_bite, "BowArmState direction reversal must trigger brief pre-slip rosin bite");

        // Explicit rebow() also triggers the bridge-wood thud + pre-slip bite
        for _ in 0..2400 {
            let _ = s.process_sample(&p);
        }
        s.rebow();
        let mut rebow_thud = false;
        for _ in 0..64 {
            let _ = s.process_sample(&p);
            if s.wood_thud_dur > 0.0 && s.wood_thud_amp > 0.0 {
                rebow_thud = true;
                break;
            }
        }
        assert!(rebow_thud, "explicit rebow() must trigger bridge-wood thud");

        // Legato string crossing must NOT trigger wood thud
        s.note_on_crossing(76.0, 0.85, &p, 0);
        assert_eq!(s.wood_thud_dur, 0.0);
        assert_eq!(s.preslip_bite_dur, 0.0);

        // 2. Bow-position (beta) co-modulation when virtual_player > 0:
        //    closer to bridge (smaller beta) at ff (expr > 0.6), toward fingerboard (larger beta) at pp (expr < 0.35),
        //    and neutral when virtual_player == 0.
        let measure_beta = |expr: f64, vp: f64| -> f64 {
            let mut pp = ViolinParams { expression: expr, bow_unsteady: 0.0, ..ViolinParams::default() };
            pp.bow_position = 0.11;
            let mut st = BowedString::new(InstrumentKind::Violin, fs, 13);
            st.player.virtual_player = vp;
            st.note_on(69.0, 0.75, &pp, 0);
            st.note_pos_jitter = 0.0;
            st.bow_env = 0.0; // silence micro-dance so beta_t reflects exact co-modulation
            st.control_tick(&pp);
            st.beta_t
        };
        let beta_pp = measure_beta(0.18, 0.75);
        let beta_mf = measure_beta(0.50, 0.75);
        let beta_ff = measure_beta(0.95, 0.75);
        let beta_pp_off = measure_beta(0.18, 0.0);
        let beta_ff_off = measure_beta(0.95, 0.0);
        assert!(
            beta_ff < beta_mf - 0.008,
            "ff (expr > 0.6) should move beta closer to bridge: ff={beta_ff:.4} vs mf={beta_mf:.4}"
        );
        assert!(
            beta_pp > beta_mf + 0.008,
            "pp (expr < 0.35) should move beta toward fingerboard: pp={beta_pp:.4} vs mf={beta_mf:.4}"
        );
        assert!(
            (beta_pp_off - beta_ff_off).abs() < 1e-9,
            "virtual_player == 0 should not co-modulate beta: pp={beta_pp_off:.5}, ff={beta_ff_off:.5}"
        );
    }

    #[test]
    fn dynamic_controls_slew_without_zippering_and_12ms_gap_rearticulates() {
        let fs = 48_000.0;
        let mut p = ViolinParams::default();
        let mut s = BowedString::new(InstrumentKind::Violin, fs, 61);
        s.note_on(69.0, 0.80, &p, 0);
        for _ in 0..4800 {
            assert!(s.process_sample(&p).is_finite());
        }

        // Step all 5 dynamic controls sharply: slewed states must track smoothly (~15 ms tau)
        // without anomalous zipper spikes above the steady-state Helmholtz corner.
        p.brightness = 0.90;
        p.bow_position = 0.06;
        p.bow_noise = 0.85;
        p.fullness = 0.85;
        p.bow_pressure = 0.80;
        let mut prev2 = 0.0;
        let mut prev1 = 0.0;
        let mut step_max_d2 = 0.0_f64;
        // Run 15 ms (720 samples): one-pole with 15 ms tau should travel ~63% of the step
        for i in 0..720 {
            let y = s.process_sample(&p);
            assert!(y.is_finite());
            if i >= 2 {
                step_max_d2 = step_max_d2.max((y - 2.0 * prev1 + prev2).abs());
            }
            prev2 = prev1;
            prev1 = y;
        }
        assert!(
            s.bright_s > 0.70 && s.bright_s < 0.82,
            "brightness should slew smoothly (~15 ms tau): got {:.4}",
            s.bright_s
        );
        assert!(
            s.bow_pos_s > 0.070 && s.bow_pos_s < 0.088,
            "bow_position should slew smoothly (~15 ms tau): got {:.4}",
            s.bow_pos_s
        );
        assert!(
            s.bow_noise_s > 0.68 && s.bow_noise_s < 0.78,
            "bow_noise should slew smoothly (~15 ms tau): got {:.4}",
            s.bow_noise_s
        );
        assert!(
            s.fullness_s > 0.68 && s.fullness_s < 0.78,
            "fullness should slew smoothly (~15 ms tau): got {:.4}",
            s.fullness_s
        );
        assert!(
            s.bow_pres_s > 0.65 && s.bow_pres_s < 0.75,
            "bow_pressure should slew smoothly (~15 ms tau): got {:.4}",
            s.bow_pres_s
        );
        // Let slewed controls settle into steady sul ponticello and compare steady Helmholtz corner d2
        for _ in 0..4800 {
            let _ = s.process_sample(&p);
        }
        let mut steady_max_d2 = 0.0_f64;
        for i in 0..720 {
            let y = s.process_sample(&p);
            assert!(y.is_finite());
            if i >= 2 {
                steady_max_d2 = steady_max_d2.max((y - 2.0 * prev1 + prev2).abs());
            }
            prev2 = prev1;
            prev1 = y;
        }
        assert!(
            step_max_d2 <= steady_max_d2 * 1.5 + 0.05,
            "rapid dynamic control step must not zipper above steady Helmholtz corner: step={step_max_d2:.4}, steady={steady_max_d2:.4}"
        );

        // 12 ms detached bow-change gap must NOT be swallowed by rejoin(), allowing crisp re-articulation.
        s.note_off();
        for _ in 0..576 {
            // 12 ms at 48 kHz
            assert!(s.process_sample(&p).is_finite());
        }
        assert_eq!(
            s.rejoin(71.0, &p),
            None,
            "12 ms detached bow-change gap must break slur rather than rejoin"
        );
        s.note_on(71.0, 0.80, &p, 0);
        assert_eq!(s.stroke_kind, 0);
        assert!(s.bow_env <= 0.65, "detached re-articulation should dip bow_env cleanly");
    }

    #[test]
    fn pitch_tracked_rosin_hpf_suppresses_sub_f0_without_crackle_or_slip_loss() {
        let fs = 48_000.0;
        let p = ViolinParams { bow_noise: 0.5, bow_catch: 0.5, ..ViolinParams::default() };
        for midi in [69.0_f64, 76.0] {
            let f0 = midi_to_hz(midi);
            let mut s = BowedString::new(InstrumentKind::Violin, fs, 83);
            s.note_on(midi, 0.8, &p, 0);
            let n = (fs * 0.40) as usize;
            let skip = (fs * 0.12) as usize;
            let mut c_f0 = 0.0;
            let mut s_f0 = 0.0;
            let mut c_sub = 0.0;
            let mut s_sub = 0.0;
            let mut prev2 = 0.0;
            let mut prev1 = 0.0;
            let mut max_d2 = 0.0_f64;
            for i in 0..n {
                let y = s.process_sample(&p);
                assert!(y.is_finite());
                if i >= 2 {
                    max_d2 = max_d2.max((y - 2.0 * prev1 + prev2).abs());
                }
                prev2 = prev1;
                prev1 = y;
                if i >= skip {
                    let t = i as f64 / fs;
                    let ph0 = TWO_PI * f0 * t;
                    // Probe sub-f0 band at 0.35 * f0 (well below 0.85 * f0 Butterworth HPF)
                    let phs = TWO_PI * (0.35 * f0) * t;
                    c_f0 += y * ph0.cos();
                    s_f0 += y * ph0.sin();
                    c_sub += y * phs.cos();
                    s_sub += y * phs.sin();
                }
            }
            let mag_f0 = (c_f0 * c_f0 + s_f0 * s_f0).sqrt();
            let mag_sub = (c_sub * c_sub + s_sub * s_sub).sqrt();
            let ratio_db = 20.0 * ((mag_f0 + 1e-12) / (mag_sub + 1e-12)).log10();
            assert!(
                ratio_db > 25.0,
                "MIDI {midi} sub-f0 energy should be deeply suppressed below f0: ratio={ratio_db:.1} dB"
            );
            assert!(max_d2 < 0.25, "MIDI {midi} must remain crackle-free: max_d2={max_d2:.4}");
        }
    }

    #[test]
    fn exciter_ssm_control_passivity_reset_and_zero_crackle() {
        let fs = 48_000.0;
        assert!(
            core::mem::size_of::<ExciterSsmWeights16>() < 12_288,
            "ExciterSsmWeights16 must stay < 12 KB"
        );

        // 1. Default identity_zero() weights at exciter_ssm=1.0 match exciter_ssm=0.0 bit-for-bit.
        let p0 = ViolinParams { exciter_ssm: 0.0, ..ViolinParams::default() };
        let p1 = ViolinParams { exciter_ssm: 1.0, ..ViolinParams::default() };
        let mut s0 = BowedString::new(InstrumentKind::Violin, fs, 73);
        let mut s1 = BowedString::new(InstrumentKind::Violin, fs, 73);
        s0.note_on(69.0, 0.8, &p0, 0);
        s1.note_on(69.0, 0.8, &p1, 0);
        for _ in 0..4800 {
            let y0 = s0.process_sample(&p0);
            let y1 = s1.process_sample(&p1);
            assert_eq!(y0, y1, "identity_zero weights must be exact pure-physics bypass");
        }

        // 2. Non-zero causal weights respect strict passivity (e_phys == 0.0 -> 0.0),
        //    alpha_max <= 0.25, deterministic reset, and zero crackle (d2 < 0.25).
        let mut w = ExciterSsmWeights16::identity_zero();
        w.alpha_max = 0.25;
        w.in_w[0][0] = 0.8;
        w.in_w[1][1] = 0.6;
        w.block1.alpha[0] = 600.0;
        w.block1.omega[0] = TWO_PI as f32 * 900.0;
        w.block1.b_re[0] = 300.0;
        w.block1.c_re[0] = 1.0;
        w.block1.d_skip[0] = 0.5;
        w.block1.glu_w_val[0][0] = 1.0;
        w.block1.res_scale[0] = 0.5;
        w.readout.skip_w[0] = 0.25;

        let mut sa = BowedString::new(InstrumentKind::Violin, fs, 73);
        let mut sb = BowedString::new(InstrumentKind::Violin, fs, 73);
        sa.set_exciter_ssm_weights(w.clone());
        sb.set_exciter_ssm_weights(w);
        // Idle silence: strict energy passivity e_phys == 0.0 -> 0.0
        assert_eq!(sa.exciter_ssm.tick_with_energy([0.0; SSM_IN_DIM], 0.0), 0.0);
        assert!(sa.exciter_ssm.alpha_max() <= 0.25);

        sa.note_on(69.0, 0.8, &p1, 0);
        sb.note_on(69.0, 0.8, &p0, 0);
        let mut max_diff = 0.0_f64;
        let mut max_d2 = 0.0_f64;
        let mut prev2 = 0.0;
        let mut prev1 = 0.0;
        for i in 0..4800 {
            let ya = sa.process_sample(&p1);
            let yb = sb.process_sample(&p0);
            assert!(ya.is_finite() && yb.is_finite());
            max_diff = max_diff.max((ya - yb).abs());
            if i >= 2 {
                max_d2 = max_d2.max((ya - 2.0 * prev1 + prev2).abs());
            }
            prev2 = prev1;
            prev1 = ya;
        }
        assert!(max_diff > 1e-4, "non-zero SSM weights must modulate excitation: max_diff={max_diff}");
        assert!(max_d2 < 0.25, "SSM residual must remain crackle-free: max_d2={max_d2}");

        // Deterministic reset after kill()
        sa.kill();
        sb.kill();
        sa.attack_rng = Rng::new(73 ^ 0x4E6F_7465_4A69_7474);
        sb.attack_rng = Rng::new(73 ^ 0x4E6F_7465_4A69_7474);
        sa.note_on(69.0, 0.8, &p1, 0);
        sb.note_on(69.0, 0.8, &p1, 0);
        for _ in 0..512 {
            assert_eq!(sa.process_sample(&p1), sb.process_sample(&p1));
        }
    }

    #[test]
    fn schelleng_governor_prevents_scratch_across_pressure_and_four_strings_differentiate() {
        let fs = 48_000.0;
        // 1. Verify 4-string physical gauge / winding / bridge-coupling differentiation
        let (rho_g, lp_g, kc_g, _, yv_g) = InstrumentKind::Violin.string_gauge_physics(0);
        let (rho_d, lp_d, _, _, _) = InstrumentKind::Violin.string_gauge_physics(1);
        let (rho_a, lp_a, _, _, _) = InstrumentKind::Violin.string_gauge_physics(2);
        let (rho_e, lp_e, kc_e, _, yv_e) = InstrumentKind::Violin.string_gauge_physics(3);
        assert!(rho_g > rho_d && rho_d > rho_a && rho_a > rho_e, "wound low strings must have higher torsional admittance than steel E5");
        assert!(lp_e < lp_a && kc_e < kc_g, "steel E5 must tame HF wire glare relative to middle/low strings");
        assert!(yv_g > yv_e, "bass-bar G3 must couple stronger vertical admittance than soundpost E5");
        let _ = lp_g;
        let _ = lp_d;

        // 2. High bow_pressure (0.88) at soft-medium expression (0.48) + rapid 12 ms detached bow changes
        //    must stay cleanly Helmholtz-locked without f0/2 subharmonic scratch or d2 > 0.25 crackle.
        let p_heavy = ViolinParams {
            expression: 0.52,
            bow_pressure: 0.88,
            bow_position: 0.16,
            bow_noise: 0.85,
            ..ViolinParams::default()
        };
        let mut s = BowedString::new(InstrumentKind::Violin, fs, 131);
        let notes = [62.0_f64, 65.0, 69.0, 70.0];
        for (idx, &midi) in notes.iter().enumerate() {
            if idx > 0 {
                s.note_off();
                for _ in 0..576 {
                    // 12 ms detached bow-change gap
                    assert!(s.process_sample(&p_heavy).is_finite());
                }
            }
            s.note_on(midi, 0.85, &p_heavy, 0);
            let f0 = midi_to_hz(midi);
            let seg = (fs * 0.22) as usize;
            let skip = (fs * 0.06) as usize;
            let (mut cf, mut sf, mut cs, mut ss) = (0.0, 0.0, 0.0, 0.0);
            let (mut p2, mut p1, mut max_d2) = (0.0, 0.0, 0.0_f64);
            for i in 0..seg {
                let y = s.process_sample(&p_heavy);
                assert!(y.is_finite());
                if i >= 2 {
                    max_d2 = max_d2.max((y - 2.0 * p1 + p2).abs());
                }
                p2 = p1;
                p1 = y;
                if i >= skip {
                    let t = i as f64 / fs;
                    cf += y * (TWO_PI * f0 * t).cos();
                    sf += y * (TWO_PI * f0 * t).sin();
                    cs += y * (TWO_PI * 0.5 * f0 * t).cos();
                    ss += y * (TWO_PI * 0.5 * f0 * t).sin();
                }
            }
            let ratio_db = 20.0 * ((cf.hypot(sf) + 1e-12) / (cs.hypot(ss) + 1e-12)).log10();
            assert!(
                ratio_db > 14.0,
                "Schelleng governor must keep MIDI {midi} at pres=0.88 free of f0/2 scratch: f0/sub={ratio_db:.1} dB"
            );
            assert!(max_d2 < 0.25, "MIDI {midi} had crackle spike: max_d2={max_d2:.4}");
        }

        // 3. Explicit extreme bow_pressure = 1.0 releases governor for deliberate crunch/scratch force.
        let p_clean = ViolinParams { bow_pressure: 0.88, ..ViolinParams::default() };
        let p_crush = ViolinParams { bow_pressure: 1.00, ..ViolinParams::default() };
        let mut sc = BowedString::new(InstrumentKind::Violin, fs, 7);
        let mut sx = BowedString::new(InstrumentKind::Violin, fs, 7);
        sc.note_on(69.0, 0.8, &p_clean, 0);
        sx.note_on(69.0, 0.8, &p_crush, 0);
        for _ in 0..4800 {
            let _ = sc.process_sample(&p_clean);
            let _ = sx.process_sample(&p_crush);
        }
        assert!(
            sx.fb_t > sc.fb_t * 1.4,
            "bow_pressure=1.0 should release Schelleng ceiling for deliberate crunch: crush={:.3} vs clean={:.3}",
            sx.fb_t,
            sc.fb_t
        );
    }

    #[test]
    fn cello_wolf_matches_zhang_woodhouse_2014_and_prony_rosin_advects() {
        // 1. Zhang & Woodhouse (2014) JASA Table II measured player-held cello mobility: 175.1 Hz, Q = 13.4
        assert!((InstrumentKind::Cello.wolf_hz() - 175.1).abs() < 1e-9);
        assert!((InstrumentKind::Cello.wolf_q() - 13.4).abs() < 1e-9);

        // 2. 4-pole s^{-1/2} Prony rosin steady-state resistance & hot-hair advection cooling
        let mut r_slow = ThermalElastoPlasticRosin::new(96_000.0);
        let mut r_fast = ThermalElastoPlasticRosin::new(96_000.0);
        for _ in 0..12_000 {
            let _ = r_slow.step_wave_coupled(0.40, 1.30, 0.9, 0.22, 0.25, false, 0.0);
            let _ = r_fast.step_wave_coupled(0.40, 1.30, 0.9, 0.22, 0.25, false, 12.0);
        }
        assert!(r_slow.temp > r_slow.t_amb + 5.0, "Prony bank must warm: {}", r_slow.temp);
        assert!(
            r_fast.temp < r_slow.temp,
            "hot-hair advection must cool slow Prony poles: fast={:.2} vs slow={:.2}",
            r_fast.temp,
            r_slow.temp
        );
        // Verify all 4 Prony thermal modes are active and strictly non-negative
        assert!(r_slow.temp_modes.iter().all(|&m| m.is_finite() && m > 0.0));
    }

    #[test]
    fn bridge_rocking_hill_is_passive_bounded_and_resets_cleanly() {
        let fs = 48_000.0;
        let p_ff = ViolinParams {
            expression: 0.90,
            bow_pressure: 0.68,
            bow_noise: 0.65,
            ..ViolinParams::default()
        };
        let mut s = BowedString::new(InstrumentKind::Violin, fs, 31);
        assert_eq!(s.rock_tilt_s, 0.0);
        // Idle unexcited bridge must remain strictly bit-exact silent
        for _ in 0..256 {
            assert_eq!(s.process_sample(&p_ff), 0.0);
        }

        // Sweep all 4 violin strings cleanly with bounded slope and finite active bridge rocking state
        for (idx, &midi) in [55.0, 62.0, 69.0, 76.0].iter().enumerate() {
            let mut st = BowedString::new(InstrumentKind::Violin, fs, 31 + idx as u64);
            st.note_on(midi, 0.85, &p_ff, 0);
            let mut prev2 = 0.0_f64;
            let mut prev1 = 0.0_f64;
            let mut peak = 0.0_f64;
            let mut max_d2 = 0.0_f64;
            for i in 0..9600 {
                let y = st.process_sample(&p_ff);
                assert!(y.is_finite(), "MIDI {midi} produced non-finite output");
                peak = peak.max(y.abs());
                if i >= 2 {
                    max_d2 = max_d2.max((y - 2.0 * prev1 + prev2).abs());
                }
                prev2 = prev1;
                prev1 = y;
            }
            assert!(peak > 0.01 && peak < 8.0, "MIDI {midi} out of bounded range: peak={peak:.4}");
            assert!(max_d2 < 0.28, "MIDI {midi} click spike detected: max_d2={max_d2:.4}");
            assert!(st.rock_tilt_s.is_finite() && st.rock_tilt_s.abs() > 1e-4, "bridge rocking tilt must activate");
            st.kill();
            assert_eq!(st.rock_tilt_s, 0.0);
            assert_eq!(st.energy, 0.0);
            assert_eq!(st.process_sample(&p_ff), 0.0);
        }
    }
}
