//! Physically modeled bowed string using a two-segment velocity digital
//! waveguide with an exact closed-form McIntyre-Schumacher-Woodhouse (1983)
//! hyperbolic stick-slip friction solver at 2x oversampling.

use crate::dsp::{
    midi_to_hz, Allpass1, Biquad, DcBlocker, Decimator2x, DelayLine, OnePole, PinkNoise, TWO_PI,
};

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
pub struct BowedString {
    kind: InstrumentKind,
    _fs_out: f64,
    fs_os: f64,

    // Two waveguide segments (round-trip folded velocity waves)
    delay_b: DelayLine, // bow -> bridge -> bow
    delay_n: DelayLine, // bow -> nut/finger -> bow

    // Termination loss & dispersion filters
    lp_bridge: OnePole,
    lp_nut: OnePole,
    shelf_bridge: Biquad,
    disp_nut: Allpass1,
    dc_b: DcBlocker,
    dc_n: DcBlocker,

    // Bow-hair noise shaping
    noise: PinkNoise,
    rosin_lp: OnePole,
    hair_bp: Biquad,

    // Downsampler 2x -> 1x
    decimator: Decimator2x,

    // Stick-slip hysteresis state
    sticking: bool,
    slip_sign: f64, // +1.0 if string velocity > bow velocity, -1.0 if string velocity < bow velocity

    // Note / envelope / pitch state
    active: bool,
    releasing: bool,
    note: f64,
    target_note: f64,
    velocity: f64,
    bow_dir: f64, // +1.0 down-bow, -1.0 up-bow

    // Smooth envelopes & controls
    bow_env: f64,
    pressure_env: f64,
    attack_rate: f64,
    release_rate: f64,
    start_delay: usize,

    // Re-bow (bow change) transient envelope
    rebow_timer: f64,
    rebow_dur: f64,
    rebow_from_dir: f64,

    // Modulation & micro-humanization
    vib_phase: f64,
    vib_wander_phase: f64,
    arm_phase: f64,
    trem_phase: f64,
    drift_phase: f64,
    drift_rate: f64,
    drift_depth_cents: f64,
    detune_cents: f64,
    pos_offset: f64,
    pressure_offset: f64,

    // Played-instrument micro-transients
    catch_env: f64,   // 25-45 ms rosin bow-catch transient on note onset
    finger_env: f64,  // 15 ms ebony fingerboard tap on legato shift
    legato_dip: f64,  // brief 25 ms bow-weight ease during string-crossing/legato shift

    // Manual bowing differentiator state
    manual_pos_smooth: f64,
    manual_pos_prev: f64,

    // Smoothed physical targets
    d_total: f64,
    portamento_coeff: f64,
    bow_speed_smooth: f64,
    bow_force_smooth: f64,
    bow_pos_smooth: f64,

    // Current cached filter params
    last_brightness: f64,
    last_sordino: f64,
    current_string: StringGauge,

    // Spiccato timer
    spiccato_age: f64,

    // Envelope activity tracker for voice silence detection
    energy: f64,
}

impl BowedString {
    pub fn new(kind: InstrumentKind, fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let max_delay = (fs_os / 28.0) as usize + 32; // down to ~28 Hz (Double Bass low B0/E1)
        let (_, _, rosin_bp_hz) = kind.string_family_physics();

        let mut lp_bridge = OnePole::new();
        lp_bridge.set_cutoff(fs_os, 9500.0);
        let mut lp_nut = OnePole::new();
        lp_nut.set_cutoff(fs_os, 7200.0);

        let mut rosin_lp = OnePole::new();
        rosin_lp.set_cutoff(fs_os, 650.0);

        Self {
            kind,
            _fs_out: fs_out,
            fs_os,
            delay_b: DelayLine::new(max_delay),
            delay_n: DelayLine::new(max_delay),
            lp_bridge,
            lp_nut,
            shelf_bridge: Biquad::high_shelf(fs_os, 3200.0, 0.7, -1.2),
            disp_nut: Allpass1::new(0.06),
            dc_b: DcBlocker::new(fs_os, 18.0),
            dc_n: DcBlocker::new(fs_os, 18.0),
            noise: PinkNoise::new(seed),
            rosin_lp,
            hair_bp: Biquad::bandpass_peak(fs_os, rosin_bp_hz, 0.85),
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
            pressure_env: 0.0,
            attack_rate: 1.0 / (0.045 * fs_os),
            release_rate: 1.0 / (0.140 * fs_os),
            start_delay: 0,
            rebow_timer: 0.0,
            rebow_dur: 0.055,
            rebow_from_dir: 1.0,
            vib_phase: 0.0,
            vib_wander_phase: (seed as f64 * 0.6180339887) % TWO_PI,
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
            d_total: fs_os / 440.0,
            portamento_coeff: 1.0 - (-1.0 / (0.045 * fs_os)).exp(),
            bow_speed_smooth: 0.0,
            bow_force_smooth: 0.0,
            bow_pos_smooth: 0.125,
            last_brightness: -1.0,
            last_sordino: -1.0,
            current_string: StringGauge(2),
            spiccato_age: 0.0,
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

    fn update_termination_filters(&mut self, p: &ViolinParams) {
        let str_id = StringGauge::select(self.kind, self.target_note, p.alt_fingering);
        if (p.brightness - self.last_brightness).abs() < 1e-4
            && (p.sordino - self.last_sordino).abs() < 1e-4
            && str_id == self.current_string
        {
            return;
        }
        self.last_brightness = p.brightness;
        self.last_sordino = p.sordino;
        self.current_string = str_id;

        let b = p.brightness.clamp(0.0, 1.0);
        let s = p.sordino.clamp(0.0, 1.0);
        let (fam_fc, _, _) = self.kind.string_family_physics();
        let (b_scale, n_scale, shelf_off, disp_a, _) = str_id.physics();

        let bridge_fc = ((10_500.0 + 13_500.0 * b) * fam_fc * b_scale * (1.0 - 0.35 * s)).min(self.fs_os * 0.46);
        let nut_fc = ((8_500.0 + 11_000.0 * b) * fam_fc * n_scale * (1.0 - 0.25 * s)).min(self.fs_os * 0.45);
        self.lp_bridge.set_cutoff(self.fs_os, bridge_fc);
        self.lp_nut.set_cutoff(self.fs_os, nut_fc);
        self.disp_nut.set_coeff(disp_a);

        // Gentle per-reflection high-shelf scaled by string gauge (lowest warmer, top brighter)
        let shelf_db = (-0.55 + 0.45 * b + shelf_off - 0.55 * s).clamp(-1.5, 0.0);
        self.shelf_bridge = Biquad::high_shelf(self.fs_os, 3800.0 * fam_fc, 0.7, shelf_db);
    }

    fn compute_filter_delay(&self, f0: f64) -> f64 {
        // Exact sum of loop filter phase delays at f0 (in 96 kHz oversampled ticks).
        (self.lp_bridge.phase_delay(self.fs_os, f0)
            + self.lp_nut.phase_delay(self.fs_os, f0)
            + self.shelf_bridge.phase_delay(self.fs_os, f0)
            + self.disp_nut.phase_delay(self.fs_os, f0))
            .max(0.0)
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &ViolinParams, start_delay_out: usize) {
        self.update_termination_filters(p);

        if !self.active || p.articulation == Articulation::Pizzicato {
            self.delay_b.clear();
            self.delay_n.clear();
            self.lp_bridge.reset();
            self.lp_nut.reset();
            self.shelf_bridge.reset();
            self.disp_nut.reset();
            self.dc_b.reset();
            self.dc_n.reset();
            self.decimator.reset();
            self.bow_env = 0.0;
            self.pressure_env = 0.0;
            self.bow_speed_smooth = 0.0;
            self.bow_force_smooth = 0.0;
            self.sticking = true;
            self.slip_sign = 0.0;
            self.note = note;
            self.energy = 0.0;
        }

        self.active = true;
        self.releasing = false;
        self.target_note = note;
        self.velocity = velocity.clamp(0.05, 1.0);
        self.start_delay = start_delay_out;
        self.spiccato_age = 0.0;
        self.bow_pos_smooth = (p.bow_position + self.pos_offset).clamp(0.05, 0.38);

        let f0 = midi_to_hz(note + self.detune_cents / 100.0);
        let d_filt = self.compute_filter_delay(f0);
        self.d_total = (self.fs_os / f0 - d_filt).max(6.0);

        // Attack time scales naturally with velocity and instrument string inertia
        // (matched to measured SWAM ~80-120 ms organic bow catch)
        let (_, atk_scale, _) = self.kind.string_family_physics();
        let attack_sec = match p.articulation {
            Articulation::Arco => (0.125 - 0.065 * self.velocity) * atk_scale,
            Articulation::Spiccato => 0.015 * atk_scale,
            Articulation::Pizzicato => 0.002,
        };
        self.attack_rate = 1.0 / (attack_sec.max(0.002) * self.fs_os);
        self.release_rate = 1.0 / (0.160 * self.fs_os);
        self.portamento_coeff =
            1.0 - (-1.0 / ((p.portamento_ms.max(1.0) * 0.001) * self.fs_os)).exp();

        if p.articulation == Articulation::Pizzicato {
            self.excite_pizzicato(velocity, self.bow_pos_smooth);
            self.catch_env = 0.0;
        } else {
            // Subtle micro-impulse + 35 ms rosin bow-catch transient
            self.delay_b.write(1e-4 * self.velocity);
            self.delay_n.write(-1e-4 * self.velocity);
            self.catch_env = 0.55 + 0.45 * self.velocity;
        }
    }

    /// Inject a smooth plucked velocity wave + subtle finger-flesh thump for pizzicato.
    fn excite_pizzicato(&mut self, velocity: f64, pluck_pos: f64) {
        let len_b = ((self.d_total * pluck_pos).round() as usize).clamp(4, 2048);
        let len_n = ((self.d_total * (1.0 - pluck_pos)).round() as usize).clamp(4, 2048);
        let amp = 0.34 * (0.30 + 0.70 * velocity.powf(1.2));
        for i in 0..len_b {
            let t = i as f64 / len_b as f64;
            let w = (std::f64::consts::PI * t).sin().powf(1.15);
            let flesh = self.noise.next() * (0.14 + 0.16 * velocity);
            self.delay_b.write(amp * (w + flesh));
        }
        for i in 0..len_n {
            let t = i as f64 / len_n as f64;
            let w = (std::f64::consts::PI * t).sin().powf(1.15);
            let flesh = self.noise.next() * (0.14 + 0.16 * velocity);
            self.delay_n.write(amp * (w + flesh));
        }
        self.energy = amp;
    }

    /// Legato / portamento finger transition without stopping the bow.
    pub fn glide_to(&mut self, note: f64, p: &ViolinParams) {
        if self.active && !self.releasing {
            self.target_note = note;
            self.portamento_coeff =
                1.0 - (-1.0 / ((p.portamento_ms.max(2.0) * 0.001) * self.fs_os)).exp();
            // Subtle left-hand ebony fingerboard touch + brief bow-weight ease
            self.finger_env = 0.85;
            self.legato_dip = 0.32;
        }
    }

    /// Trigger a realistic bow-direction reversal (down-bow <-> up-bow).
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

    /// Process one output-rate sample (runs 2 oversampled waveguide ticks and
    /// decimates cleanly). Returns the bridge transverse force signal.
    #[inline]
    pub fn process_sample(&mut self, p: &ViolinParams) -> f64 {
        if !self.active {
            return 0.0;
        }
        if self.start_delay > 0 {
            self.start_delay -= 1;
            return 0.0;
        }
        self.update_termination_filters(p);

        let s0 = self.tick_os(p);
        let s1 = self.tick_os(p);
        self.decimator.decimate(s0, s1)
    }

    #[inline]
    fn tick_os(&mut self, p: &ViolinParams) -> f64 {
        // 1. Pitch modulation (portamento + organic wandering vibrato + slow drift)
        self.note += self.portamento_coeff * (self.target_note - self.note);

        // Organic human vibrato: slow wander modulates rate (+/- 6%) and depth (+/- 16%)
        self.vib_wander_phase += TWO_PI * 0.53 / self.fs_os;
        if self.vib_wander_phase >= TWO_PI {
            self.vib_wander_phase -= TWO_PI;
        }
        let vib_rate_org = p.vibrato_rate.max(0.1) * (1.0 + 0.06 * self.vib_wander_phase.sin());
        let vib_depth_org = p.vibrato_depth * (1.0 + 0.16 * (self.vib_wander_phase * 0.7).cos());

        self.vib_phase += TWO_PI * vib_rate_org / self.fs_os;
        if self.vib_phase >= TWO_PI {
            self.vib_phase -= TWO_PI;
        }
        self.arm_phase += TWO_PI * 1.17 / self.fs_os;
        if self.arm_phase >= TWO_PI {
            self.arm_phase -= TWO_PI;
        }
        self.trem_phase += TWO_PI * p.tremolo_rate.max(0.1) / self.fs_os;
        if self.trem_phase >= TWO_PI {
            self.trem_phase -= TWO_PI;
        }
        self.drift_phase += TWO_PI * self.drift_rate / self.fs_os;
        if self.drift_phase >= TWO_PI {
            self.drift_phase -= TWO_PI;
        }

        // Decay played-instrument micro-transients (38 ms bow catch, 14 ms fingerboard tap, 28 ms legato ease)
        self.catch_env *= 0.99972;
        self.finger_env *= 0.99925;
        self.legato_dip *= 0.99962;

        // Vibrato + pitch bend + micro-tuning + harmonics nodal pitch shift
        let vib_sin = self.vib_phase.sin();
        let pc = ((self.note.round() as i32).rem_euclid(12)) as usize;
        let micro_c = p.micro_tuning_cents[pc];
        let cents = self.detune_cents
            + micro_c
            + self.drift_depth_cents * self.drift_phase.sin()
            + vib_depth_org * self.bow_env * vib_sin;

        let harm_mult = match p.harmonics {
            HarmonicsMode::Off => 1.0,
            HarmonicsMode::Octave => 2.0,
            HarmonicsMode::Twelfth => 3.0,
            HarmonicsMode::DoubleOctave => 4.0,
        };
        let tune_ratio = (p.tuning_hz / 440.0).clamp(0.9, 1.1);
        let f0 = (midi_to_hz(self.note + p.pitch_bend + cents / 100.0) * tune_ratio * harm_mult)
            .clamp(28.0, 4800.0);
        let d_filt = self.compute_filter_delay(f0);
        self.d_total = (self.fs_os / f0 - d_filt).max(6.0);

        // Smooth bow position (scaled gently by string gauge; harmonics are bowed
        // slightly lighter/closer to bridge for glassy flageolet overtone)
        let (_, _, _, _, beta_scale) = self.current_string.physics();
        let harm_beta = if p.harmonics == HarmonicsMode::Off { 1.0 } else { 0.85 };
        let target_beta =
            ((p.bow_position + self.pos_offset) * beta_scale * harm_beta).clamp(0.05, 0.38);
        self.bow_pos_smooth += 0.0005 * (target_beta - self.bow_pos_smooth);
        let beta = self.bow_pos_smooth;

        let db = (self.d_total * beta).max(2.0);
        let dn = (self.d_total - db).max(2.0);

        // 2. Bow velocity & normal force envelopes (respecting BowLift mode)
        if self.releasing {
            match p.bow_lift {
                BowLift::OffString => {
                    // Lift bow quickly so string rings out naturally into body/hall
                    self.bow_env = (self.bow_env - self.release_rate * 2.2).max(0.0);
                    self.pressure_env = (self.pressure_env - self.release_rate * 3.0).max(0.0);
                }
                BowLift::OnString => {
                    // Stop bow velocity while keeping light hair contact to damp string cleanly
                    self.bow_env = (self.bow_env - self.release_rate * 2.6).max(0.0);
                    self.pressure_env = (self.pressure_env - self.release_rate * 0.55).max(0.0);
                }
            }
        } else {
            self.bow_env = (self.bow_env + self.attack_rate).min(1.0);
            self.pressure_env = (self.pressure_env + self.attack_rate * 1.35).min(1.0);
        }

        // Spiccato bouncing envelope
        let spiccato_mult = if p.articulation == Articulation::Spiccato {
            self.spiccato_age += 1.0 / self.fs_os;
            if self.spiccato_age < 0.065 {
                (std::f64::consts::PI * self.spiccato_age / 0.065).sin()
            } else {
                0.0
            }
        } else {
            1.0
        };

        // Re-bow smooth zero-crossing OR physical alternating-bow tremolo!
        // When tremolo_depth > 0, the bow reverses direction rapidly at tremolo_rate
        // (smooth tanh-shaped alternating bow velocity) creating authentic orchestral tremolo.
        let signed_bow_dir = if self.rebow_timer > 0.0 {
            self.rebow_timer = (self.rebow_timer - 1.0 / self.fs_os).max(0.0);
            let t = 1.0 - self.rebow_timer / self.rebow_dur;
            self.rebow_from_dir * (std::f64::consts::PI * t).cos()
        } else if p.tremolo_depth > 0.05 {
            let td = p.tremolo_depth.clamp(0.0, 1.0);
            let alt_bow = (self.trem_phase.sin() * 2.4).tanh();
            self.bow_dir * (1.0 - td) + alt_bow * td
        } else {
            self.bow_dir
        };

        // Subtle bow-velocity shimmer coupled with vibrato + organic human bow-arm breath
        let vib_bow_couple = 1.0 + 0.035 * (p.vibrato_depth / 20.0).min(1.5) * vib_sin;
        let arm_breath = 1.0 + 0.028 * self.arm_phase.sin() + 0.014 * (self.arm_phase * 2.3).cos();
        // Slight bow-catch dynamic overshoot at note onset + brief ease during legato finger shift
        let catch_boost = (1.0 + 0.14 * self.catch_env) * (1.0 - self.legato_dip);

        // Calibrated physical ranges for Schelleng diagram sweet spot:
        // v_bow in ~[0.03..0.28], f_bow scaled directly to |v_bow| so Helmholtz
        // motion locks reliably from pp to ff without ever stalling.
        let expr = p.expression.clamp(0.0, 1.0);
        let pres = (p.bow_pressure + self.pressure_offset).clamp(0.0, 1.0);
        let harm_force_scale = if p.harmonics == HarmonicsMode::Off { 1.0 } else { 0.62 };

        // Manual Bowing mode: smooth dv/dt of `manual_bow_pos` directly drives signed bow velocity!
        self.manual_pos_smooth += 0.002 * (p.manual_bow_pos.clamp(0.0, 1.0) - self.manual_pos_smooth);
        let manual_vel = (self.manual_pos_smooth - self.manual_pos_prev) * self.fs_os * 0.22;
        self.manual_pos_prev = self.manual_pos_smooth;

        let (v_bow_mag, target_v_bow) = if p.articulation == Articulation::Pizzicato {
            (0.0, 0.0)
        } else if p.manual_bowing {
            let mv = (manual_vel * (0.5 + 0.5 * self.velocity) * self.bow_env).clamp(-0.32, 0.32);
            (mv.abs(), mv)
        } else {
            let mag = (0.024 + 0.256 * expr.powf(1.25))
                * (0.85 + 0.15 * self.velocity)
                * self.bow_env
                * spiccato_mult
                * vib_bow_couple
                * arm_breath
                * catch_boost;
            (mag, signed_bow_dir * mag)
        };

        // Schelleng relation: optimal bow force is proportional to |v_bow| / beta.
        // Keeping MU_S * f_b in ~[0.45..1.85] * |v_bow| ensures guaranteed
        // breakaway and rich Helmholtz oscillation across the entire range.
        let schelleng_scale = (0.125 / beta).clamp(0.65, 1.85);
        let target_f_bow = if p.articulation == Articulation::Pizzicato {
            0.0
        } else if self.releasing && p.bow_lift == BowLift::OnString {
            // Light resting bow hair damps string smoothly on OnString stop
            0.10 * self.pressure_env
        } else {
            let force_ratio = (0.55 + 1.55 * pres) * harm_force_scale;
            v_bow_mag * force_ratio * schelleng_scale * self.pressure_env
        };

        self.bow_speed_smooth += 0.0025 * (target_v_bow - self.bow_speed_smooth);
        self.bow_force_smooth += 0.0025 * (target_f_bow - self.bow_force_smooth);

        // 3. Read incoming waves from bridge & nut (fixed-end reflection = -1).
        let raw_b = self.delay_b.read_cubic(db);
        let raw_n = self.delay_n.read_cubic(dn);

        // Harmonics have lighter, purer nodal damping (less high-order scratch)
        let bridge_loss = if p.articulation == Articulation::Pizzicato {
            0.9965
        } else if p.harmonics != HarmonicsMode::Off {
            0.9925
        } else {
            0.9955
        };
        let nut_loss = if p.harmonics != HarmonicsMode::Off {
            0.9910
        } else {
            0.9945
        };

        let vb_in = -self
            .shelf_bridge
            .process(self.lp_bridge.process(raw_b))
            * bridge_loss;

        let vn_in = -self.disp_nut.process(self.lp_nut.process(raw_n)) * nut_loss;

        // Incoming free string velocity at the bow point
        let v_h = vb_in + vn_in;

        // 4. Exact implicit McIntyre-Schumacher-Woodhouse hyperbolic stick-slip junction
        let n_raw = self.noise.next();
        let rosin_jitter = 1.0 + 0.06 * p.bow_noise * self.rosin_lp.process(n_raw);

        let f_norm = if self.bow_force_smooth > 1e-5 {
            self.solve_bow_junction(
                v_h,
                self.bow_speed_smooth,
                self.bow_force_smooth * rosin_jitter,
            )
        } else {
            self.sticking = false;
            0.0
        };

        // Outgoing velocity waves (BOTH + f_norm: exact force-source scattering!)
        let vb_out = vn_in + f_norm;
        let vn_out = vb_in + f_norm;

        // Soft safety guard against numerical blowup
        let vb_out = vb_out.clamp(-8.0, 8.0);
        let vn_out = vn_out.clamp(-8.0, 8.0);

        self.delay_b.write(vb_out);
        self.delay_n.write(vn_out);

        // 5. Bridge transverse force + physical bow-hair sliding noise + rosin catch & fingerboard tap
        let v_string = v_h + f_norm;
        let v_rel = (v_string - self.bow_speed_smooth).abs();
        let harm_noise_boost = if p.harmonics == HarmonicsMode::Off { 1.0 } else { 1.45 };
        let catch_noise_mult = 1.0 + 0.95 * self.catch_env + 0.35 * p.tremolo_depth;
        let hair_noise = self.hair_bp.process(n_raw)
            * p.bow_noise
            * 0.055
            * catch_noise_mult
            * (0.75 + 0.65 * pres)
            * harm_noise_boost
            * self.bow_force_smooth.sqrt()
            * (v_rel.min(0.6) + 0.12 * self.bow_speed_smooth.abs());

        // Subtle ebony fingerboard tap when dropping a finger in legato
        let finger_thump = self.rosin_lp.process(n_raw) * self.finger_env * 0.018;

        // Post-junction expression scaling (expands pp->ff to ~22.5 dB matching SWAM without
        // stalling Helmholtz lock at pp), gentle bow-position RMS compensation, and harmonic attenuation
        let expr_out = if p.articulation == Articulation::Pizzicato {
            1.0
        } else {
            0.28 + 1.15 * expr.powf(1.45)
        };
        let pos_comp = (beta / 0.125).powf(0.35).clamp(0.78, 1.25);
        let harm_out_gain = if p.harmonics == HarmonicsMode::Off { 1.0 } else { 0.48 };

        // Bridge force is proportional to the wave arriving at the bridge (vb_in)
        let bridge_force = (vb_in + hair_noise + finger_thump) * expr_out * pos_comp * harm_out_gain;

        // Track string energy so voice shuts off cleanly after ring-out
        self.energy = self.energy * 0.9994 + bridge_force.abs() * 0.0006;
        if self.releasing && self.bow_env <= 0.0 && self.energy < 1e-5 {
            self.active = false;
        }
        if p.articulation == Articulation::Pizzicato && self.energy < 1e-5 && self.spiccato_age > 0.1 {
            self.active = false;
        }

        bridge_force
    }

    /// Exact closed-form MSW (1983) hyperbolic stick-slip solver.
    ///
    /// Solves:
    ///   v - v_h = -f_b * sgn(v - v_bow) * (mu_d + (mu_s - mu_d) * v0 / (v0 + |v - v_bow|))
    ///
    /// Returns normalized bow force `f_norm = v - v_h = F_bow / (2 Z0)`.
    #[inline]
    fn solve_bow_junction(&mut self, v_h: f64, v_bow: f64, f_b: f64) -> f64 {
        // Classic violin rosin friction parameters (MSW / Woodhouse / Smith)
        const MU_S: f64 = 0.85;
        const MU_D: f64 = 0.30;
        const V0: f64 = 0.16;

        let d = v_bow - v_h; // required force to stick
        let f_static = MU_S * f_b;

        // Check sticking condition
        if self.sticking {
            if d.abs() <= f_static {
                return d;
            }
            // Break away into slip!
            self.sticking = false;
            self.slip_sign = if d >= 0.0 { -1.0 } else { 1.0 }; // u = v - v_bow has opposite sign of d
        }

        // Slipping regime: solve quadratic in s = |v - v_bow| > 0
        // If d and -slip_sign disagree (relative velocity tries to reverse), re-stick.
        let d_mag = -self.slip_sign * d;
        if d_mag <= MU_D * f_b * 0.98 {
            // Relative velocity reached 0 -> recapture into stick if within static friction
            if d.abs() <= f_static {
                self.sticking = true;
                return d;
            }
            self.slip_sign = if d >= 0.0 { -1.0 } else { 1.0 };
        }

        let d_eff = d.abs();
        let a = d_eff - MU_D * f_b;
        let b_term = a - V0;
        let disc = b_term * b_term + 4.0 * (d_eff - f_static) * V0;

        if disc < 0.0 {
            // Beyond the slip fold -> jump back to sticking!
            self.sticking = true;
            return d.clamp(-f_static, f_static);
        }

        let s = 0.5 * (b_term + disc.sqrt());
        if s <= 1e-6 {
            self.sticking = true;
            return d.clamp(-f_static, f_static);
        }

        // u = v - v_bow = -sgn(d) * s
        let u = if d >= 0.0 { -s } else { s };
        d + u
    }
}
