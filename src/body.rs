//! Physically inspired 28-mode violin body resonator + sympathetic open-string
//! bridge coupling (G3, D4, A4, E5).
//!
//! Mode frequencies and Q-factors follow published violin bridge-admittance
//! measurements (Hutchins, Jansson, Schleske, Woodhouse):
//!   - A0 (Helmholtz air): ~276 Hz
//!   - CBR / B1- / A1 / B1+: ~405, 465, 495, 535 Hz
//!   - Mid-plate cluster: 680 - 1800 Hz
//!   - Bridge hill: 2050 - 3450 Hz
//!   - Upper wood radiation: 3850 - 8500 Hz

use crate::bowed_string::InstrumentKind;
use crate::dsp::{midi_to_hz, Biquad, DcBlocker, DelayLine, OnePole};

const NUM_MODES: usize = 28;

// Fitted 28-mode body tables (optimized against 0-click 9-note SWAM Solo Strings
// CoreAudio HAL captures: Violin 3.33 dB, Viola 4.93 dB, Cello 3.76 dB, Bass 4.70 dB weighted MAE).
const VIOLIN_MODES: [(f64, f64, f64, f64); NUM_MODES] = [
    ( 272.0, 14.0,  0.484,  0.456),
    ( 405.0, 14.0, -2.441, -2.299),
    ( 462.0, 13.0,  2.091,  1.969),
    ( 495.0, 13.0,  1.246,  1.174),
    ( 524.0, 16.0,  2.364,  2.226),
    ( 611.8,  7.7, -0.160, -0.150),
    ( 755.0,  8.0, -1.231, -1.159),
    ( 865.0,  7.5,  0.608,  0.572),
    ( 985.0,  7.5, -0.572, -0.538),
    (1140.0,  8.0,  0.618,  0.582),
    (1280.0,  7.5, -0.618, -0.582),
    (1440.0,  6.0,  0.051,  0.048),
    (1630.0,  8.4, -0.015, -0.015),
    (1820.0,  7.5, -0.803, -0.757),
    (2040.0,  8.0,  0.376,  0.354),
    (2280.0,  7.5,  0.515,  0.485),
    (2540.0,  7.5,  0.618,  0.582),
    (2820.0,  6.3, -0.185, -0.175),
    (3120.0,  7.0,  0.407,  0.383),
    (3450.0,  6.5, -0.654, -0.616),
    (3850.0,  6.0,  0.628,  0.592),
    (4320.0,  5.5, -1.390, -1.309),
    (4860.0,  5.2,  1.184,  1.115),
    (5500.0,  4.8, -0.906, -0.854),
    (6250.0,  4.5,  0.762,  0.718),
    (7120.0,  4.2, -0.628, -0.592),
    (8100.0,  3.8,  1.184,  1.115),
    (9250.0,  3.5, -0.762, -0.718),
];

const VIOLA_MODES: [(f64, f64, f64, f64); NUM_MODES] = [
    ( 272.0, 14.0,  2.446,  2.304),
    ( 405.0, 11.2, -3.270, -3.080),
    ( 462.0, 16.2, -1.772, -1.668),
    ( 495.0, 16.2, -1.339, -1.261),
    ( 524.0, 16.0, -2.745, -2.585),
    ( 698.2,  6.8,  0.103,  0.097),
    ( 755.0,  8.0, -0.309, -0.291),
    ( 865.0,  7.5,  0.566,  0.533),
    ( 985.0,  7.5,  0.191,  0.179),
    (1140.0,  8.0, -0.206, -0.194),
    (1280.0,  7.5, -0.618, -0.582),
    (1440.0,  7.5,  0.639,  0.601),
    (1630.0,  7.5,  0.206,  0.194),
    (1820.0,  7.5, -0.412, -0.388),
    (2040.0,  8.0,  1.112,  1.048),
    (2280.0,  7.5, -0.324, -0.306),
    (2667.0,  7.6,  0.031,  0.029),
    (2820.0,  7.0, -1.082, -1.018),
    (3120.0,  7.0,  0.670,  0.630),
    (3450.0,  7.3, -0.618, -0.582),
    (3850.0,  6.0, -0.206, -0.194),
    (4320.0,  5.5,  0.263,  0.247),
    (4860.0,  5.2,  0.319,  0.301),
    (5500.0,  4.8, -0.412, -0.388),
    (6250.0,  4.5,  0.618,  0.582),
    (7120.0,  4.7, -0.165, -0.155),
    (8100.0,  3.8, -0.180, -0.170),
    (10175.0, 3.5,  0.566,  0.533),
];

const CELLO_MODES: [(f64, f64, f64, f64); NUM_MODES] = [
    ( 312.8, 11.2,  2.524,  2.377),
    ( 421.2, 12.6, -2.153, -2.027),
    ( 462.0, 13.0,  2.627,  2.473),
    ( 495.0, 14.6, -0.474, -0.446),
    ( 524.0, 16.0,  1.241,  1.169),
    ( 665.0,  8.5,  1.298,  1.222),
    ( 755.0,  9.0, -0.505, -0.475),
    ( 865.0,  7.5,  1.056,  0.994),
    ( 985.0,  7.5, -2.024, -1.906),
    (1140.0,  8.0,  0.268,  0.252),
    (1280.0,  7.5,  0.417,  0.393),
    (1440.0,  7.5,  0.484,  0.456),
    (1564.8,  7.5, -0.809, -0.761),
    (1892.8,  6.7, -0.149, -0.141),
    (2121.6,  7.2,  0.031,  0.029),
    (2462.4,  8.4, -0.031, -0.029),
    (2540.0,  7.5,  0.618,  0.582),
    (2820.0,  7.0, -0.582, -0.548),
    (3120.0,  7.0,  0.520,  0.490),
    (3450.0,  6.5, -0.417, -0.393),
    (3850.0,  6.0,  0.489,  0.461),
    (4320.0,  5.5, -0.700, -0.660),
    (4860.0,  5.2,  0.690,  0.650),
    (5500.0,  5.4, -0.180, -0.170),
    (6500.0,  4.5,  0.304,  0.286),
    (7120.0,  4.2, -0.592, -0.558),
    (8748.0,  2.7,  0.221,  0.209),
    (9250.0,  3.5, -0.556, -0.524),
];

const BASS_MODES: [(f64, f64, f64, f64); NUM_MODES] = [
    ( 258.4,  8.4, -3.008, -2.832),
    ( 445.5, 14.0,  1.313,  1.237),
    ( 462.0, 16.3,  1.581,  1.489),
    ( 519.8,  8.3,  0.165,  0.155),
    ( 524.0, 16.0,  3.517,  3.313),
    ( 630.2,  8.6, -0.149, -0.141),
    ( 755.0,  8.0, -1.148, -1.082),
    ( 951.5,  8.4, -0.361, -0.340),
    ( 985.0,  7.5, -0.948, -0.892),
    (1140.0,  8.0,  0.577,  0.543),
    (1280.0,  7.5,  0.242,  0.228),
    (1440.0,  6.8,  0.458,  0.432),
    (1797.1,  6.0, -0.175, -0.165),
    (1820.0,  7.5, -1.442, -1.358),
    (2142.0, 10.0,  0.438,  0.412),
    (2280.0,  7.5, -2.266, -2.134),
    (2540.0,  7.5,  1.401,  1.319),
    (2820.0,  5.0, -0.206, -0.194),
    (3120.0,  7.0,  0.618,  0.582),
    (3450.0,  6.5, -0.670, -0.630),
    (3850.0,  5.4,  0.206,  0.194),
    (4320.0,  5.5, -1.416, -1.334),
    (4860.0,  5.2,  1.138,  1.072),
    (5500.0,  4.8, -0.597, -0.563),
    (6250.0,  4.5,  0.407,  0.383),
    (7120.0,  4.2, -0.670, -0.631),
    (8100.0,  3.8,  0.500,  0.470),
    (9250.0,  3.9, -0.340, -0.320),
];

pub struct ViolinBody {
    fs: f64,
    kind: InstrumentKind,
    modes: [Biquad; NUM_MODES],
    gain_l: [f64; NUM_MODES],
    gain_r: [f64; NUM_MODES],
    // Post-body tonal shaping (fullness, bridge-hill warmth & sordino mute)
    air_hp: Biquad,
    fullness_l: Biquad,
    fullness_r: Biquad,
    body_tilt_l: Biquad,
    body_tilt_r: Biquad,
    sordino_lp_l: Biquad,
    sordino_lp_r: Biquad,
    sordino_nasal_l: Biquad,
    sordino_nasal_r: Biquad,
    dc_l: DcBlocker,
    dc_r: DcBlocker,
    last_sordino: f64,
    last_brightness: f64,
    last_fullness: f64,
}

impl ViolinBody {
    pub fn new(fs: f64, kind: InstrumentKind, body_size_scale: f64) -> Self {
        let mut modes = [Biquad::bypass(); NUM_MODES];
        let mut gain_l = [0.0; NUM_MODES];
        let mut gain_r = [0.0; NUM_MODES];

        let table = match kind {
            InstrumentKind::Violin => &VIOLIN_MODES,
            InstrumentKind::Viola => &VIOLA_MODES,
            InstrumentKind::Cello => &CELLO_MODES,
            InstrumentKind::Bass => &BASS_MODES,
        };
        let scale = kind.body_scale() * body_size_scale;
        for (i, &(hz, q, gl, gr)) in table.iter().enumerate() {
            let f = (hz * scale).clamp(32.0, fs * 0.45);
            modes[i] = Biquad::bandpass_peak(fs, f, q);
            gain_l[i] = gl;
            gain_r[i] = gr;
        }

        let fullness_eq = Biquad::peaking(fs, (420.0 * kind.body_scale()).clamp(75.0, 500.0), 1.1, 0.0);
        let body_tilt = Biquad::high_shelf(fs, (2200.0 * kind.body_scale()).clamp(350.0, 4000.0), 0.65, -2.5);
        let sordino_lp = Biquad::lowpass(fs, 18000.0, 0.707);
        let sordino_nasal = Biquad::peaking(fs, (900.0 * kind.body_scale()).clamp(220.0, 1400.0), 1.6, 0.0);

        Self {
            fs,
            kind,
            modes,
            gain_l,
            gain_r,
            air_hp: Biquad::highpass(fs, kind.air_hp_hz(), 0.707),
            fullness_l: fullness_eq,
            fullness_r: fullness_eq,
            body_tilt_l: body_tilt,
            body_tilt_r: body_tilt,
            sordino_lp_l: sordino_lp,
            sordino_lp_r: sordino_lp,
            sordino_nasal_l: sordino_nasal,
            sordino_nasal_r: sordino_nasal,
            dc_l: DcBlocker::new(fs, 16.0),
            dc_r: DcBlocker::new(fs, 16.0),
            last_sordino: -1.0,
            last_brightness: -1.0,
            last_fullness: -1.0,
        }
    }

    pub fn update_controls(&mut self, brightness: f64, fullness: f64, sordino: f64) {
        if (brightness - self.last_brightness).abs() < 1e-4
            && (fullness - self.last_fullness).abs() < 1e-4
            && (sordino - self.last_sordino).abs() < 1e-4
        {
            return;
        }
        self.last_brightness = brightness;
        self.last_fullness = fullness;
        self.last_sordino = sordino;

        let b = brightness.clamp(0.0, 1.0);
        let f = fullness.clamp(0.0, 1.0);
        let s = sordino.clamp(0.0, 1.0);

        // Fullness Gain: shapes the A0/B1 main wood body warmth (-6 dB .. +6 dB)
        let full_db = (f - 0.5) * 12.0;
        let full_fc = (420.0 * self.kind.body_scale()).clamp(75.0, 500.0);
        let full = Biquad::peaking(self.fs, full_fc, 1.05, full_db);
        self.fullness_l = full;
        self.fullness_r = full;

        // Brightness tilts the upper body radiation smoothly (0 dB at default brightness=0.55)
        let tilt_db = (b - 0.55) * 10.0;
        let tilt_fc = (2100.0 * self.kind.body_scale()).clamp(450.0, 2200.0);
        let tilt = Biquad::high_shelf(self.fs, tilt_fc, 0.65, tilt_db);
        self.body_tilt_l = tilt;
        self.body_tilt_r = tilt;

        // Sordino (bridge mute) rolls off the bridge hill and adds subtle nasal warmth;
        // even with sordino=0, apply a smooth instrument-appropriate wood-radiation lowpass.
        let base_lp = match self.kind {
            InstrumentKind::Violin => 9500.0,
            InstrumentKind::Viola => 9500.0,
            InstrumentKind::Cello => 8500.0,
            InstrumentKind::Bass => 3600.0,
        };
        let mute_fc = (base_lp * (0.75 + 0.55 * b) * (1.0 - 0.72 * s)).clamp(450.0, 14000.0);
        let lp = Biquad::lowpass(self.fs, mute_fc, 0.707);
        let nasal = Biquad::peaking(self.fs, 920.0, 1.5, 3.2 * s);
        self.sordino_lp_l = lp;
        self.sordino_lp_r = lp;
        self.sordino_nasal_l = nasal;
        self.sordino_nasal_r = nasal;
    }

    #[inline]
    pub fn process_stereo(&mut self, bridge_force: f64) -> (f64, f64) {
        let x = self.air_hp.process(bridge_force);
        let mut l = x * 0.06;
        let mut r = x * 0.06;

        for i in 0..NUM_MODES {
            let m = self.modes[i].process(x);
            l += m * self.gain_l[i];
            r += m * self.gain_r[i];
        }

        // Sordino adds bridge mass: ~-6 dB overall attenuation when fully muted
        // (matched to measured SWAM Sordino -8.2 dB RMS delta).
        let mute_gain = 1.0 - 0.50 * self.last_sordino.clamp(0.0, 1.0);
        let norm = 0.62 * mute_gain;
        let l = self.dc_l.process(self.sordino_nasal_l.process(
            self.sordino_lp_l
                .process(self.body_tilt_l.process(self.fullness_l.process(l * norm))),
        ));
        let r = self.dc_r.process(self.sordino_nasal_r.process(
            self.sordino_lp_r
                .process(self.body_tilt_r.process(self.fullness_r.process(r * norm))),
        ));
        (l, r)
    }

    pub fn reset(&mut self) {
        for m in &mut self.modes {
            m.reset();
        }
        self.air_hp.reset();
        self.body_tilt_l.reset();
        self.body_tilt_r.reset();
        self.sordino_lp_l.reset();
        self.sordino_lp_r.reset();
        self.sordino_nasal_l.reset();
        self.sordino_nasal_r.reset();
        self.dc_l.reset();
        self.dc_r.reset();
    }
}

/// Sympathetic resonance bank for the 4 open violin strings: G3, D4, A4, E5.
pub struct SympatheticStrings {
    delays: [DelayLine; 4],
    lps: [OnePole; 4],
    d_samples: [f64; 4],
}

impl SympatheticStrings {
    pub fn new(fs: f64, kind: InstrumentKind) -> Self {
        let open_midi = kind.open_midi();
        let open_hz = [
            midi_to_hz(open_midi[0]),
            midi_to_hz(open_midi[1]),
            midi_to_hz(open_midi[2]),
            midi_to_hz(open_midi[3]),
        ];
        let max_len = (fs / 28.0) as usize + 16;
        let mut delays = std::array::from_fn(|_| DelayLine::new(max_len));
        let mut lps = [OnePole::new(); 4];
        let mut d_samples = [0.0; 4];

        let (fam_fc, _, _) = kind.string_family_physics();
        for i in 0..4 {
            lps[i].set_cutoff(fs, (3600.0 + i as f64 * 900.0) * fam_fc);
            let pd = lps[i].phase_delay(fs, open_hz[i]);
            d_samples[i] = (fs / open_hz[i] - pd).max(2.0);
            delays[i].clear();
        }

        Self {
            delays,
            lps,
            d_samples,
        }
    }

    #[inline]
    pub fn process(&mut self, bridge_in: f64) -> f64 {
        let mut sum = 0.0;
        let drive = bridge_in * 0.012;
        for i in 0..4 {
            let y = self.lps[i].process(self.delays[i].read_cubic(self.d_samples[i])) * 0.9968;
            self.delays[i].write(y + drive);
            sum += y;
        }
        sum * 0.25
    }

    pub fn reset(&mut self) {
        for d in &mut self.delays {
            d.clear();
        }
        for lp in &mut self.lps {
            lp.reset();
        }
    }
}
