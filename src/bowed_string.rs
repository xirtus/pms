//! Physically modeled bowed string using a two-segment velocity digital
//! waveguide with an exact closed-form McIntyre-Schumacher-Woodhouse (1983)
//! hyperbolic stick-slip friction solver at 2x oversampling.

pub fn dbg(i: usize, default: f64) -> f64 {
    static D: std::sync::OnceLock<Vec<f64>> = std::sync::OnceLock::new();
    let v = D.get_or_init(|| std::env::var("PMS_DBG").map(|s| s.split(',').map(|x| x.parse().unwrap_or(f64::NAN)).collect()).unwrap_or_default());
    match v.get(i) { Some(x) if x.is_finite() => *x, _ => default }
}

use crate::dsp::{midi_to_hz, Allpass1, Decimator2x, DelayLine, OnePole, PinkNoise, TWO_PI};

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
            // Fitted against 0-click 9-note SWAM Solo Strings captures
            Self::Violin => 285.0,
            Self::Viola => 195.0,
            Self::Cello => 70.0,
            Self::Bass => 28.0,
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
    /// 1st harmonic (light finger at 1/2 string length -> glassy octave flageolet)
    Octave,
    /// 2nd harmonic (light finger at 1/3 string length -> airy octave+fifth flageolet)
    Twelfth,
    /// 3rd harmonic (light finger at 1/4 string length -> double-octave flageolet, SWAM CC21=115)
    DoubleOctave,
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
            // Quarter-tone E-half-flat (-50c) and B-half-flat (-50c)
            Self::MaqamRast => [0.0, 0.0, 0.0, 0.0, -50.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -50.0],
            // Quarter-tone D-half-flat / E-half-flat around D root
            Self::MaqamBayati => [0.0, 0.0, 0.0, 0.0, -50.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -50.0],
            // Augmented second flavor (Db slightly low, F# slightly high)
            Self::MaqamHijaz => [0.0, -12.0, 0.0, 0.0, -14.0, 0.0, 0.0, 0.0, -12.0, 0.0, 0.0, -14.0],
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub struct ViolinParams {
    /// Expression / bow speed [0.0..1.0]
    pub expression: f64,
    /// Bow normal force / pressure [0.0..1.0]
    pub bow_pressure: f64,
    /// Bow position as fraction of string length from bridge [0.05..0.38]
    /// (~0.07 sul ponticello, ~0.12 normal, ~0.24 sul tasto)
    pub bow_position: f64,
    /// Timbral brightness [0.0..1.0]
    pub brightness: f64,
    /// Low-mid body fullness [0.0..1.0] (SWAM Fullness Gain)
    pub fullness: f64,
    /// Vibrato rate in Hz
    pub vibrato_rate: f64,
    /// Vibrato depth in cents (0..50)
    pub vibrato_depth: f64,
    /// Tremolo / bow-speed modulation depth [0.0..1.0]
    pub tremolo_depth: f64,
    /// Tremolo rate in Hz
    pub tremolo_rate: f64,
    /// Portamento / legato glide time in ms
    pub portamento_ms: f64,
    /// Sordino (bridge mute) [0.0..1.0]
    pub sordino: f64,
    /// Rosin / bow-hair noise amount [0.0..1.0]
    pub bow_noise: f64,
    /// Sympathetic open-string resonance mix [0.0..1.0]
    pub sympathetic: f64,
    /// Hall / stage ambience amount [0.0..1.0] (SWAM Ambience Amount)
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
    /// Alternate fingering string shift (0 = auto, +1 = warmer lower string)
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
    /// Master output volume
    pub volume: f64,
    /// Articulation mode
    pub articulation: Articulation,
}

impl Default for ViolinParams {
    fn default() -> Self {
        Self {
            expression: 0.72,
            bow_pressure: 0.48,
            bow_position: 0.125,
            brightness: 0.55,
            fullness: 0.50,
            vibrato_rate: 5.5,
            vibrato_depth: 12.0,
            tremolo_depth: 0.0,
            tremolo_rate: 12.2,
            portamento_ms: 45.0,
            sordino: 0.0,
            bow_noise: 0.35,
            sympathetic: 0.18,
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
            volume: 1.0,
            articulation: Articulation::Arco,
        }
    }
}

/// Physical string gauge index (0 = lowest/thickest string, 3 = highest/thinnest).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct StringGauge(usize);

impl StringGauge {
    fn select(kind: InstrumentKind, midi_note: f64, alt_fingering: i8) -> Self {
        let open = kind.open_midi();
        let base = if midi_note < open[1] {
            0
        } else if midi_note < open[2] {
            1
        } else if midi_note < open[3] {
            2
        } else {
            3
        };
        Self((base - alt_fingering as i32).clamp(0, 3) as usize)
    }

    /// (bridge_fc_scale, nut_fc_scale, shelf_db_offset, disp_coeff, beta_scale)
    fn physics(self) -> (f64, f64, f64, f64, f64) {
        match self.0 {
            0 => (0.88, 0.85, -0.15, 0.075, 1.04), // lowest wound string: warm
            1 => (1.15, 1.10, 0.00, 0.060, 1.00),  // lower-mid string: balanced
            2 => (1.65, 1.55, 0.25, 0.045, 0.90),  // upper-mid string: singing
            _ => (2.25, 2.05, 0.35, 0.030, 0.84),  // top string: brilliant
        }
    }
}

/// Single physically modeled bowed string running internally at 2x oversampling.
///
/// Two travelling-wave segments (bow-bridge, bow-nut) meet at a hysteretic
/// stick-slip junction. Round-trip losses are defined *per period* (a lowpass
/// whose corner is a harmonic number and a flat loss in dB per period), so the
/// Helmholtz corner has the same shape on every note and the free decay after
/// the bow lifts follows the measured dB/s of a real string.
pub struct BowedString {
    kind: InstrumentKind,
    fs_os: f64,

    delay_b: DelayLine, // bow -> bridge -> bow
    delay_n: DelayLine, // bow -> nut/finger -> bow
    lp_bridge: OnePole,
    disp_nut: Allpass1,

    noise: PinkNoise,
    noise_lp: OnePole,
    decimator: Decimator2x,

    sticking: bool,
    slip_sign: f64,

    active: bool,
    releasing: bool,
    note: f64,
    target_note: f64,
    velocity: f64,
    bow_dir: f64,

    bow_env: f64,
    pres_env: f64,
    atk_rate: f64,
    start_delay: usize,

    rebow_timer: f64,
    rebow_dur: f64,
    rebow_from_dir: f64,

    vib_phase: f64,
    vib_wander_phase: f64,
    vib_env: f64,
    arm_phase: f64,
    trem_phase: f64,
    drift_phase: f64,
    drift_rate: f64,
    drift_depth_cents: f64,
    detune_cents: f64,
    pos_offset: f64,
    pressure_offset: f64,

    catch_env: f64,
    finger_env: f64,
    legato_dip: f64,

    manual_pos_smooth: f64,
    manual_pos_prev: f64,

    porta_coeff: f64,
    current_string: StringGauge,
    spiccato_age: f64,
    age: f64,

    // control-rate targets and their audio-rate smoothed values
    ctrl: u32,
    d_t: f64,
    d: f64,
    beta_t: f64,
    beta: f64,
    vb_t: f64,
    vb: f64,
    fb_t: f64,
    fb: f64,
    g_b: f64,
    g_n: f64,
    out_gain_t: f64,
    out_gain: f64,
    noise_amt: f64,
    v0: f64,
    tors_rho: f64,
    tors_a: f64,
    tors_x: f64,
    tors_y: f64,
    d_prev: f64,

    energy: f64,
}

const MU_S: f64 = 0.8;
const MU_D: f64 = 0.3;
const CTRL: u32 = 8;
/// Bow speed (wave units) at full expression.
const V_MAX: f64 = 0.25;

/// SWAM-style expression law: bow speed is linear in CC11 above a dead zone.
#[inline]
pub(crate) fn expression_to_speed(e: f64) -> f64 {
    let x = (e.clamp(0.0, 1.0) - 0.18) / 0.82;
    0.5 * (x + (x * x + 0.002).sqrt())
}

impl BowedString {
    pub fn new(kind: InstrumentKind, fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let max_delay = (fs_os / 24.0) as usize + 32;
        let mut noise_lp = OnePole::new();
        noise_lp.set_cutoff(fs_os, 3000.0);
        Self {
            kind,
            fs_os,
            delay_b: DelayLine::new(max_delay),
            delay_n: DelayLine::new(max_delay),
            lp_bridge: OnePole::new(),
            disp_nut: Allpass1::new(0.0),
            noise: PinkNoise::new(seed),
            noise_lp,
            decimator: Decimator2x::new(fs_os),
            sticking: true,
            slip_sign: 0.0,
            active: false,
            releasing: false,
            note: 69.0,
            target_note: 69.0,
            velocity: 0.8,
            bow_dir: 1.0,
            bow_env: 0.0,
            pres_env: 0.0,
            atk_rate: 1.0,
            start_delay: 0,
            rebow_timer: 0.0,
            rebow_dur: 0.055,
            rebow_from_dir: 1.0,
            vib_phase: 0.0,
            vib_wander_phase: (seed as f64 * 0.6180339887) % TWO_PI,
            vib_env: 0.0,
            arm_phase: (seed as f64 * 0.3819660113) % TWO_PI,
            trem_phase: (seed as f64 * 0.7548776662) % TWO_PI,
            drift_phase: 0.0,
            drift_rate: 0.19,
            drift_depth_cents: 1.4,
            detune_cents: 0.0,
            pos_offset: 0.0,
            pressure_offset: 0.0,
            catch_env: 0.0,
            finger_env: 0.0,
            legato_dip: 0.0,
            manual_pos_smooth: 0.5,
            manual_pos_prev: 0.5,
            porta_coeff: 1.0,
            current_string: StringGauge(2),
            spiccato_age: 0.0,
            age: 0.0,
            ctrl: 0,
            d_t: fs_os / 440.0,
            d: fs_os / 440.0,
            beta_t: 0.1,
            beta: 0.1,
            vb_t: 0.0,
            vb: 0.0,
            fb_t: 0.0,
            fb: 0.0,
            g_b: 0.99,
            g_n: 1.0,
            out_gain_t: 1.0,
            out_gain: 1.0,
            noise_amt: 0.0,
            v0: 0.05,
            tors_rho: 0.4,
            tors_a: 0.9,
            tors_x: 0.0,
            tors_y: 0.0,
            d_prev: 0.0,
            energy: 0.0,
        }
    }

    pub fn is_active(&self) -> bool {
        self.active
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

    fn porta(&self, ms: f64) -> f64 {
        1.0 - (-(CTRL as f64) / ((ms.max(1.0) * 0.001) * self.fs_os)).exp()
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &ViolinParams, start_delay_out: usize) {
        let fresh = !self.active || p.articulation == Articulation::Pizzicato;
        if fresh {
            self.delay_b.clear();
            self.delay_n.clear();
            self.lp_bridge.reset();
            self.disp_nut.reset();
            self.decimator.reset();
            self.bow_env = 0.0;
            self.pres_env = 0.0;
            self.vb = 0.0;
            self.fb = 0.0;
            self.sticking = true;
            self.slip_sign = 0.0;
            self.tors_x = 0.0;
            self.tors_y = 0.0;
            self.note = note;
            self.energy = 0.0;
            self.vib_env = 0.0;
            self.age = 0.0;
        }
        self.active = true;
        self.releasing = false;
        self.target_note = note;
        self.velocity = velocity.clamp(0.05, 1.0);
        self.start_delay = start_delay_out;
        self.spiccato_age = 0.0;
        self.porta_coeff = self.porta(p.portamento_ms);

        let (_, atk_scale, _) = self.kind.string_family_physics();
        let attack_sec = match p.articulation {
            Articulation::Arco => (0.150 - 0.085 * self.velocity) * atk_scale,
            Articulation::Spiccato => 0.012 * atk_scale,
            Articulation::Pizzicato => 0.002,
        };
        self.atk_rate = CTRL as f64 / (attack_sec.max(0.002) * self.fs_os);
        self.ctrl = 0;
        self.control_tick(p);
        if fresh {
            self.d = self.d_t;
            self.beta = self.beta_t;
            self.out_gain = self.out_gain_t;
        }
        if p.articulation == Articulation::Pizzicato {
            self.excite_pizzicato(velocity);
            self.catch_env = 0.0;
        } else {
            self.catch_env = 0.55 + 0.45 * self.velocity;
        }
    }

    /// Pluck: the string is released from a triangle held at the bow point. In
    /// travelling velocity waves that is a constant on each segment, rounded by
    /// the width of the finger.
    fn excite_pizzicato(&mut self, velocity: f64) {
        let nb = ((self.d * self.beta).round() as usize).clamp(3, 4096);
        let nn = ((self.d * (1.0 - self.beta)).round() as usize).clamp(3, 8192);
        let amp = 0.05 * (0.25 + 0.75 * velocity.powf(1.3));
        let (ab, an) = (amp / self.beta, amp / (1.0 - self.beta));
        let soft = |i: usize, n: usize| {
            let e = (i.min(n - 1 - i) as f64 + 0.5) / (0.18 * n as f64 + 2.0);
            e.min(1.0)
        };
        for i in 0..nb {
            self.delay_b.write(ab * soft(i, nb));
        }
        for i in 0..nn {
            self.delay_n.write(an * soft(i, nn));
        }
        self.energy = amp;
    }

    /// Legato / portamento finger transition without stopping the bow.
    pub fn glide_to(&mut self, note: f64, p: &ViolinParams) {
        if self.active && !self.releasing {
            self.target_note = note;
            self.porta_coeff = self.porta(p.portamento_ms.max(2.0));
            self.finger_env = 0.85;
            self.legato_dip = 0.32;
        }
    }

    /// Bow-direction reversal (down-bow <-> up-bow).
    pub fn rebow(&mut self) {
        if self.active && !self.releasing {
            self.rebow_from_dir = self.bow_dir;
            self.bow_dir = -self.bow_dir;
            self.rebow_timer = self.rebow_dur;
            self.catch_env = 0.65;
        }
    }

    pub fn note_off(&mut self) {
        if self.active {
            self.releasing = true;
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
        self.decimator.decimate(s0, s1)
    }

    /// Gestures, pitch and loop losses, every `CTRL` oversampled ticks.
    fn control_tick(&mut self, p: &ViolinParams) {
        let dt = CTRL as f64 / self.fs_os;
        self.age += dt;
        self.note += self.porta_coeff * (self.target_note - self.note);

        let adv = |ph: &mut f64, hz: f64| {
            *ph += TWO_PI * hz * dt;
            if *ph >= TWO_PI {
                *ph -= TWO_PI;
            }
        };
        adv(&mut self.vib_wander_phase, 0.53);
        let vib_rate = p.vibrato_rate.max(0.1) * (1.0 + 0.06 * self.vib_wander_phase.sin());
        let vib_depth = p.vibrato_depth * (1.0 + 0.16 * (self.vib_wander_phase * 0.7).cos());
        adv(&mut self.vib_phase, vib_rate);
        adv(&mut self.arm_phase, 1.17);
        adv(&mut self.trem_phase, p.tremolo_rate.max(0.1));
        adv(&mut self.drift_phase, self.drift_rate);
        self.vib_env += (1.0 - self.vib_env) * (dt / 0.12).min(1.0);

        let k = dt * self.fs_os; // decays below are per oversampled tick
        self.catch_env *= 0.99972f64.powf(k);
        self.finger_env *= 0.99925f64.powf(k);
        self.legato_dip *= 0.99962f64.powf(k);

        let vib_sin = self.vib_phase.sin();
        let pc = ((self.note.round() as i32).rem_euclid(12)) as usize;
        let cents = self.detune_cents
            + p.micro_tuning_cents[pc]
            + self.drift_depth_cents * self.drift_phase.sin()
            + vib_depth * self.vib_env * vib_sin;
        let harm_mult = match p.harmonics {
            HarmonicsMode::Off => 1.0,
            HarmonicsMode::Octave => 2.0,
            HarmonicsMode::Twelfth => 3.0,
            HarmonicsMode::DoubleOctave => 4.0,
        };
        let tune_ratio = (p.tuning_hz / 440.0).clamp(0.8, 1.25);
        let f0 = (midi_to_hz(self.note + p.pitch_bend + cents / 100.0) * tune_ratio * harm_mult)
            .clamp(24.0, 0.09 * self.fs_os);

        // String: corner lowpass at a harmonic number, flat loss in dB per period.
        let gauge = StringGauge::select(self.kind, self.target_note, p.alt_fingering);
        self.current_string = gauge;
        let (b_scale, _, _, disp_a, beta_scale) = gauge.physics();
        let bright = p.brightness.clamp(0.0, 1.0);
        let sord = p.sordino.clamp(0.0, 1.0);
        let m = dbg(1, 30.0) * b_scale.sqrt() * (0.6 + 0.73 * bright) * (1.0 - 0.3 * sord);
        self.lp_bridge.set_cutoff(self.fs_os, (m * f0).min(dbg(11, 14000.0)));
        self.disp_nut.set_coeff(disp_a * dbg(6, 1.0));
        let loss_db = dbg(2, 3.4) * f0.sqrt() / f0;
        let pizz = p.articulation == Articulation::Pizzicato;
        let stop_db = if self.releasing && p.bow_lift == BowLift::OnString && !pizz { 60.0 / f0 * 8.0 } else { 0.0 };
        self.g_b = 10f64.powf(-(loss_db + stop_db) / 20.0);
        self.g_n = 1.0;
        let d_filt = self.lp_bridge.phase_delay(self.fs_os, f0) + self.disp_nut.phase_delay(self.fs_os, f0);
        self.d_t = (self.fs_os / f0 - d_filt - dbg(13, 0.36)).max(8.0);

        let harm_beta = if p.harmonics == HarmonicsMode::Off { 1.0 } else { 0.85 };
        self.beta_t = ((p.bow_position + self.pos_offset) * beta_scale * harm_beta)
            .clamp(3.2 / self.d_t, 0.40)
            .max(0.03);

        // Bow gesture.
        if self.releasing {
            let r = dt / dbg(7, 0.030);
            self.pres_env = (self.pres_env - r).max(0.0);
            self.bow_env = (self.bow_env - 0.5 * r).max(0.0);
        } else {
            self.bow_env = (self.bow_env + self.atk_rate).min(1.0);
            self.pres_env = (self.pres_env + 3.0 * self.atk_rate).min(1.0);
        }
        let spiccato = if p.articulation == Articulation::Spiccato {
            self.spiccato_age += dt;
            if self.spiccato_age < 0.065 {
                (std::f64::consts::PI * self.spiccato_age / 0.065).sin()
            } else {
                0.0
            }
        } else {
            1.0
        };
        let dir = if self.rebow_timer > 0.0 {
            self.rebow_timer = (self.rebow_timer - dt).max(0.0);
            self.rebow_from_dir * (std::f64::consts::PI * (1.0 - self.rebow_timer / self.rebow_dur)).cos()
        } else if p.tremolo_depth > 0.05 {
            let td = p.tremolo_depth.clamp(0.0, 1.0);
            self.bow_dir * (1.0 - td) + (self.trem_phase.sin() * 2.4).tanh() * td
        } else {
            self.bow_dir
        };

        let expr = expression_to_speed(p.expression);
        let pres = (p.bow_pressure + self.pressure_offset).clamp(0.0, 1.0);
        let v_full = V_MAX * expr;
        self.manual_pos_smooth += 0.03 * (p.manual_bow_pos.clamp(0.0, 1.0) - self.manual_pos_smooth);
        let manual_vel = (self.manual_pos_smooth - self.manual_pos_prev) / dt * 0.05;
        self.manual_pos_prev = self.manual_pos_smooth;
        let arm = 1.0 + 0.02 * self.arm_phase.sin() + 0.01 * (self.arm_phase * 2.3).cos();
        self.vb_t = if pizz {
            0.0
        } else if p.manual_bowing {
            (manual_vel * self.bow_env).clamp(-V_MAX, V_MAX)
        } else {
            dir * v_full * self.bow_env * spiccato * arm * (1.0 - self.legato_dip)
        };
        // Bow force rides the middle of the Schelleng wedge: F ~ v / beta.
        let kappa = dbg(0, 0.5) * (0.3 + 1.4 * pres) * if p.harmonics == HarmonicsMode::Off { 1.0 } else { 0.6 };
        let lead = dbg(8, 0.0);
        self.fb_t = if pizz {
            0.0
        } else {
            kappa / (self.beta_t * (MU_S - MU_D)) * (self.vb_t.abs() + lead * v_full * self.pres_env * (1.0 - self.bow_env)) * self.pres_env
        };
        self.noise_amt = dbg(5, 0.0) * p.bow_noise;
        self.tors_rho = dbg(9, 0.4);
        self.tors_a = (-TWO_PI * (dbg(10, 3.0) * f0).min(0.2 * self.fs_os) / self.fs_os).exp();
        self.v0 = dbg(3, 0.3) * v_full * (0.2 + 0.8 * self.bow_env) + 1e-5;
        self.out_gain_t = self.beta_t / 0.1;
    }

    #[inline]
    fn tick_os(&mut self, p: &ViolinParams) -> f64 {
        if self.ctrl == 0 {
            self.control_tick(p);
            self.ctrl = CTRL;
        }
        self.ctrl -= 1;

        self.d += 0.02 * (self.d_t - self.d);
        self.beta += 0.002 * (self.beta_t - self.beta);
        self.vb += 0.004 * (self.vb_t - self.vb);
        self.fb += 0.004 * (self.fb_t - self.fb);
        self.out_gain += 0.002 * (self.out_gain_t - self.out_gain);

        let db = (self.d * self.beta).max(2.5);
        let dn = (self.d - db).max(2.5);
        let raw_b = self.delay_b.read_cubic(db);
        let raw_n = self.delay_n.read_cubic(dn);
        let vb_in = -self.g_b * self.lp_bridge.process(raw_b);
        let vn_in = -self.g_n * self.disp_nut.process(raw_n);
        let v_h = vb_in + vn_in;

        // Torsion: part of the surface motion is the string rolling under the
        // hair. Below the first torsional resonance the twist is a spring, above
        // it the torsional wave is absorbed: a one-pole highpass admittance.
        let (rho, a) = (self.tors_rho, self.tors_a);
        let m = a * (self.tors_y - self.tors_x);
        let g = 1.0 + rho * a;
        let f = if self.fb > 1e-7 {
            let n = self.noise_lp.process(self.noise.next());
            self.solve_bow_junction(v_h + rho * m, self.vb, g * self.fb * (1.0 + self.noise_amt * n).max(0.0)) / g
        } else {
            self.sticking = false;
            0.0
        };
        self.tors_y = a * f + m;
        self.tors_x = f;
        self.delay_b.write((vn_in + f).clamp(-8.0, 8.0));
        self.delay_n.write((vb_in + f).clamp(-8.0, 8.0));

        let out = raw_b * self.out_gain;
        self.energy = self.energy * 0.9994 + out.abs() * 0.0006;
        if (self.releasing || p.articulation == Articulation::Pizzicato) && self.age > 0.1 && self.pres_env <= 0.0 && self.energy < 1e-6 {
            self.active = false;
        }
        out
    }

    /// Closed-form McIntyre-Schumacher-Woodhouse junction with a hyperbolic
    /// friction curve mu(u) = mu_d + (mu_s - mu_d) v0 / (v0 + |u|) and stick-slip
    /// hysteresis. Returns f = v - v_h = F / 2Z.
    #[inline]
    fn solve_bow_junction(&mut self, v_h: f64, v_bow: f64, f_b: f64) -> f64 {
        let v0 = self.v0;
        let d = v_bow - v_h;
        let f_static = MU_S * f_b;
        let d_prev = self.d_prev;
        self.d_prev = d;
        let slip = |d: f64| -> Option<f64> {
            let d_eff = d.abs();
            let b_term = d_eff - MU_D * f_b - v0;
            let disc = b_term * b_term + 4.0 * (d_eff - f_static) * v0;
            if disc < 0.0 {
                return None;
            }
            let s = 0.5 * (b_term + disc.sqrt());
            (s > 1e-9).then_some(if d >= 0.0 { d - s } else { d + s })
        };
        if self.sticking {
            if d.abs() <= f_static {
                return d;
            }
            self.sticking = false;
            self.slip_sign = if d >= 0.0 { -1.0 } else { 1.0 };
            // The release happened between two samples: launch a fractional step.
            let fs = slip(d).unwrap_or(d.signum() * f_static);
            let al = if dbg(12, 1.0) > 0.5 { ((f_static - d_prev.abs()) / (d.abs() - d_prev.abs()).max(1e-12)).clamp(0.0, 1.0) } else { 0.0 };
            return al * d.signum() * f_static + (1.0 - al) * fs;
        }
        let d_mag = -self.slip_sign * d;
        if d_mag <= MU_D * f_b * 0.98 {
            if d.abs() <= f_static {
                self.sticking = true;
                return d;
            }
            self.slip_sign = if d >= 0.0 { -1.0 } else { 1.0 };
        }
        match slip(d) {
            Some(f) => f,
            None => {
                self.sticking = true;
                d.clamp(-f_static, f_static)
            }
        }
    }
}
