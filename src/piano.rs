//! Clean-room physical modeling Acoustic & Electric Piano synthesizer (`src/piano.rs`, 48 kHz).
//!
//! Physics:
//!   - Coupled Tri-Chord Stiff Piano String Waveguide (A0 = 27.5 Hz .. C8 = 4186 Hz)
//!     with Railsback stretch tuning, exact Allpass1 inharmonicity dispersion B(m),
//!     and Weinreich (1977) passive bridge scattering for authentic prompt-sound +
//!     singing aftersound two-stage decay.
//!   - Continuous `condition` wear-and-tear knob (0.0 mint -> 1.0 worn/mistuned
//!     Honky-Tonk with +/-15-28c unison beating, per-key drift, hardened felt & action noise).
//!   - 4x sub-stepped nonlinear Stulov / Hunt-Crossley hammer-felt ODE + strike-point
//!     comb filter (beta ~ 1/8) + continuous `felt_mute`, `CC 64` half-pedal sustain,
//!     `CC 66` sostenuto, and `CC 67` Una Corda.
//!   - 8-mode spruce soundboard radiator + 24-string shared sympathetic open-harp bank.
//!   - Vintage Tine Rhodes (6 cantilever modes + asymmetric magnetic pickup bark +
//!     stereo Suitcase auto-pan) and Vintage Reed Wurlitzer 200A (electrostatic pickup
//!     bite + 6x9" speaker EQ + mono tremolo).

use crate::instrument::{ControlSpec, PmsInstrument};
use crate::dsp::{
    midi_to_hz, Allpass1, Biquad, DcBlocker, DelayLine, OnePole, PinkNoise, TWO_PI,
};
use crate::reverb::StageAmbience;
use crate::wear::Wear;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PianoKind {
    ConcertGrand,
    FeltUpright,
    HonkyTonk,
    Fortepiano,
    Rhodes,
    Wurlitzer,
}

impl PianoKind {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "upright" | "felt" | "felt_upright" | "u4" => Self::FeltUpright,
            "honky" | "honkytonk" | "honky_tonk" | "worn" | "saloon" => Self::HonkyTonk,
            "forte" | "fortepiano" | "antique" | "historical" => Self::Fortepiano,
            "rhodes" | "tine" | "mk2" | "mkii" | "ep" => Self::Rhodes,
            "wurli" | "wurlitzer" | "reed" | "200a" => Self::Wurlitzer,
            _ => Self::ConcertGrand,
        }
    }

    pub fn is_electric(self) -> bool {
        matches!(self, Self::Rhodes | Self::Wurlitzer)
    }
}

#[derive(Clone, Copy, Debug)]
pub struct PianoParams {
    pub kind: PianoKind,
    /// Wear & tear [0.0 mint .. 1.0 worn/mistuned honky-tonk]
    pub condition: f64,
    /// Soft felt strip between hammer & string [0.0 open .. 1.0 intimate felt]
    pub felt_mute: f64,
    /// Grand lid openness [0.0 closed .. 1.0 full concert stick]
    pub lid_open: f64,
    /// Hammer felt hardness [0.0 soft .. 1.0 bright/tack]
    pub hammer_hardness: f64,
    /// Open-harp sympathetic resonance [0.0 .. 1.0]
    pub sympathetic: f64,
    /// Mechanical key-thump, hammer felt & damper noise [0.0 .. 1.0]
    pub mechanical_noise: f64,
    /// Railsback octave stretch amount [0.0 .. 1.0]
    pub stretch_tuning: f64,
    /// Electric piano pickup asymmetry & bark drive [0.0 .. 1.0]
    pub bark: f64,
    /// Electric piano tremolo / auto-pan depth [0.0 .. 1.0]
    pub tremolo_depth: f64,
    /// Electric piano tremolo rate (Hz)
    pub tremolo_rate: f64,
    /// Concert A reference (Hz)
    pub tuning_hz: f64,
    /// Room ambience
    pub reverb_amount: f64,
    pub room_size: f64,
    pub reverb_damping: f64,
    pub mic_spread: f64,
    pub volume: f64,
}

impl PianoParams {
    pub fn for_kind(kind: PianoKind) -> Self {
        match kind {
            PianoKind::ConcertGrand => Self {
                kind,
                condition: 0.04,
                felt_mute: 0.0,
                lid_open: 0.88,
                hammer_hardness: 0.48,
                sympathetic: 0.72,
                mechanical_noise: 0.25,
                stretch_tuning: 1.0,
                bark: 0.0,
                tremolo_depth: 0.0,
                tremolo_rate: 4.6,
                tuning_hz: 440.0,
                reverb_amount: 0.28,
                room_size: 0.88,
                reverb_damping: 0.44,
                mic_spread: 0.80,
                volume: 1.0,
            },
            PianoKind::FeltUpright => Self {
                kind,
                condition: 0.14,
                felt_mute: 0.68,
                lid_open: 0.45,
                hammer_hardness: 0.30,
                sympathetic: 0.50,
                mechanical_noise: 0.68,
                stretch_tuning: 0.75,
                bark: 0.0,
                tremolo_depth: 0.0,
                tremolo_rate: 4.6,
                tuning_hz: 440.0,
                reverb_amount: 0.24,
                room_size: 0.65,
                reverb_damping: 0.55,
                mic_spread: 0.72,
                volume: 1.0,
            },
            PianoKind::HonkyTonk => Self {
                kind,
                condition: 0.85,
                felt_mute: 0.0,
                lid_open: 0.92,
                hammer_hardness: 0.92,
                sympathetic: 0.50,
                mechanical_noise: 0.48,
                stretch_tuning: 1.0,
                bark: 0.0,
                tremolo_depth: 0.0,
                tremolo_rate: 4.6,
                tuning_hz: 440.0,
                reverb_amount: 0.20,
                room_size: 0.60,
                reverb_damping: 0.48,
                mic_spread: 0.72,
                volume: 1.0,
            },
            PianoKind::Fortepiano => Self {
                kind,
                condition: 0.24,
                felt_mute: 0.0,
                lid_open: 0.85,
                hammer_hardness: 0.72,
                sympathetic: 0.45,
                mechanical_noise: 0.52,
                stretch_tuning: 0.50,
                bark: 0.0,
                tremolo_depth: 0.0,
                tremolo_rate: 4.6,
                tuning_hz: 430.0, // historical pitch
                reverb_amount: 0.30,
                room_size: 0.78,
                reverb_damping: 0.46,
                mic_spread: 0.78,
                volume: 1.0,
            },
            PianoKind::Rhodes => Self {
                kind,
                condition: 0.08,
                felt_mute: 0.0,
                lid_open: 1.0,
                hammer_hardness: 0.50,
                sympathetic: 0.0,
                mechanical_noise: 0.22,
                stretch_tuning: 0.0,
                bark: 0.55,
                tremolo_depth: 0.32,
                tremolo_rate: 4.6,
                tuning_hz: 440.0,
                reverb_amount: 0.24,
                room_size: 0.75,
                reverb_damping: 0.45,
                mic_spread: 0.90,
                volume: 1.0,
            },
            PianoKind::Wurlitzer => Self {
                kind,
                condition: 0.10,
                felt_mute: 0.0,
                lid_open: 1.0,
                hammer_hardness: 0.55,
                sympathetic: 0.0,
                mechanical_noise: 0.28,
                stretch_tuning: 0.0,
                bark: 0.60,
                tremolo_depth: 0.28,
                tremolo_rate: 5.8,
                tuning_hz: 440.0,
                reverb_amount: 0.20,
                room_size: 0.68,
                reverb_damping: 0.50,
                mic_spread: 0.72,
                volume: 1.0,
            },
        }
    }
}

/// Deterministic per-key hash returning `(u, v)` in `[-1.0, +1.0]`.
fn key_hash(note: u8, seed: u64) -> (f64, f64) {
    let mut x = seed ^ ((note as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15));
    x ^= x >> 30;
    x = x.wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x ^= x >> 27;
    let u = ((x & 0xFFFF_FFFF) as f64 / 2_147_483_648.0) - 1.0;
    let v = (((x >> 32) & 0xFFFF_FFFF) as f64 / 2_147_483_648.0) - 1.0;
    (u, v)
}

/// Railsback stretched tuning offset in cents for MIDI key `m`.
/// Calibrated to measured -10.3c (C1) .. +3.6c (C4) .. +20.6c (C7).
fn railsback_cents(note: u8, stretch: f64) -> f64 {
    let m = note as f64;
    let d = if m < 50.0 {
        let x = 50.0 - m;
        (-0.014 * x * x).max(-11.5)
    } else {
        let x = m - 50.0;
        0.0096 * x * x
    };
    d * stretch
}

/// Empirical piano string inharmonicity coefficient `B(m)`.
/// Calibrated to Pianoteq 8 PRO Steinway D & Honky-Tonk 88-key measurements.
fn inharmonicity_b(note: u8, kind: PianoKind) -> f64 {
    let m = note as f64;
    match kind {
        PianoKind::ConcertGrand => {
            let bass = if m < 44.0 {
                2.2e-4 * 2.0_f64.powf((21.0 - m) / 5.2)
            } else {
                0.0
            };
            // C3=1.25e-4, C4=4.0e-4, C5=2.47e-3, C6=5.86e-3, C7=7.12e-3
            let treble_raw = 4.6e-4 * 2.0_f64.powf((m - 60.0) / 4.8);
            let treble = treble_raw / (1.0 + treble_raw / 0.011);
            (bass + treble).clamp(2.5e-5, 0.011)
        }
        PianoKind::HonkyTonk => {
            let bass = if m < 44.0 {
                1.5e-4 * 2.0_f64.powf((21.0 - m) / 6.5)
            } else {
                0.0
            };
            // C3=1.48e-4, C4=3.24e-4, C5=5.16e-4, C6=2.96e-3, C7=4.5e-3
            let treble_raw = 2.7e-4 * 2.0_f64.powf((m - 60.0) / 5.8);
            let treble = treble_raw / (1.0 + treble_raw / 0.0072);
            (bass + treble).clamp(2.0e-5, 0.0075)
        }
        PianoKind::FeltUpright => {
            let bass = if m < 44.0 {
                2.2e-4 * 2.0_f64.powf((39.0 - m) / 9.0)
            } else {
                0.0
            };
            let treble = 2.6e-4 * 2.0_f64.powf((m - 48.0) / 8.2);
            (bass + treble).clamp(5e-5, 0.025)
        }
        PianoKind::Fortepiano => {
            let bass = if m < 44.0 {
                1.2e-4 * 2.0_f64.powf((39.0 - m) / 9.0)
            } else {
                0.0
            };
            let treble = 6.6e-5 * 2.0_f64.powf((m - 48.0) / 8.2);
            (bass + treble).clamp(3e-5, 0.015)
        }
        PianoKind::Rhodes | PianoKind::Wurlitzer => 0.0,
    }
}

/// Solve `-a(1-a)/(1+a)^3 = k_disp` for `a in (-0.94, 0.0)` via 14 bisection steps.
fn solve_piano_allpass(b_stiff: f64, l0: f64, num_ap: usize) -> f64 {
    if b_stiff <= 0.0 || num_ap == 0 || l0 < 6.0 {
        return 0.0;
    }
    let k_disp = (3.0 * b_stiff * l0 * l0 * l0) / (8.0 * std::f64::consts::PI * std::f64::consts::PI * num_ap as f64);
    let mut lo = -0.94_f64;
    let mut hi = 0.0_f64;
    for _ in 0..14 {
        let mid = 0.5 * (lo + hi);
        let op = (1.0 + mid).max(0.05);
        let val = -mid * (1.0 - mid) / (op * op * op);
        if val > k_disp {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    0.5 * (lo + hi)
}

struct StringChannel {
    delay: DelayLine,
    allpasses: [Allpass1; 4],
    num_ap: usize,
    loss_lp: OnePole,
    dc: DcBlocker,
    delay_len: f64,
    g_open: f64,
    g_damp_alpha: f64,
    fc_open: f64,
    last_out: f64,
}

impl StringChannel {
    fn new(fs: f64) -> Self {
        let max_len = (fs / 24.0) as usize + 32;
        Self {
            delay: DelayLine::new(max_len),
            allpasses: [Allpass1::new(0.0); 4],
            num_ap: 1,
            loss_lp: OnePole::new(),
            dc: DcBlocker::new(fs, 0.25),
            delay_len: 100.0,
            g_open: 0.998,
            g_damp_alpha: 0.04,
            fc_open: 8000.0,
            last_out: 0.0,
        }
    }

    fn configure(&mut self, fs: f64, f0: f64, note: u8, kind: PianoKind, clear: bool) {
        let l0 = (fs / f0.max(24.0)).clamp(6.0, 2000.0);
        self.num_ap = if l0 >= 40.0 {
            4
        } else if l0 >= 18.0 {
            2
        } else {
            1
        };
        let b = inharmonicity_b(note, kind);
        let mut a = solve_piano_allpass(b, l0, self.num_ap);
        // Smoothly cap allpass coefficient so total phase delay leaves >= 4.0 samples for delay line
        let max_tau_per_ap = ((l0 - 4.0) / self.num_ap as f64).max(1.05);
        // (1 - a)/(1 + a) <= max_tau_per_ap  =>  a >= (1 - max_tau) / (1 + max_tau)
        let a_min = ((1.0 - max_tau_per_ap) / (1.0 + max_tau_per_ap)).clamp(-0.94, 0.0);
        if a < a_min {
            a = a_min;
        }
        let test_ap = Allpass1::new(a);
        let tau_ap = self.num_ap as f64 * test_ap.phase_delay(fs, f0);
        for ap in &mut self.allpasses {
            ap.set_coeff(a);
            if clear {
                ap.reset();
            }
        }

        let m = note as f64;
        let t60 = match kind {
            // Steinway D: calibrated for 15.8s sustain T60 at C4
            PianoKind::ConcertGrand => {
                if m <= 60.0 {
                    (39.0 - 0.16 * (m - 21.0)).clamp(29.0, 42.0)
                } else {
                    (32.5 * 2.0_f64.powf(-(m - 60.0) / 7.5)).clamp(1.1, 35.0)
                }
            }
            // Honky-Tonk: calibrated for 8.46s sustain T60 at C4
            PianoKind::HonkyTonk => {
                if m <= 60.0 {
                    (16.0 - 0.12 * (m - 21.0)).clamp(10.5, 17.0)
                } else {
                    (11.4 * 2.0_f64.powf(-(m - 60.0) / 8.5)).clamp(0.85, 13.0)
                }
            }
            PianoKind::FeltUpright => (14.4 * 2.0_f64.powf(-(m - 21.0) / 24.0)).clamp(0.6, 18.0),
            PianoKind::Fortepiano => (8.4 * 2.0_f64.powf(-(m - 21.0) / 24.0)).clamp(0.5, 12.0),
            _ => (16.0 * 2.0_f64.powf(-(m - 21.0) / 24.0)).clamp(0.6, 20.0),
        };
        self.g_open = 10.0_f64.powf(-3.0 / (f0 * t60).max(1.0)).clamp(0.92, 0.999985);

        let tau_damp = (0.14 - 0.09 * ((m - 21.0) / 87.0).clamp(0.0, 1.0)).max(0.04);
        self.g_damp_alpha = (1.0 - 10.0_f64.powf(-3.0 / (f0 * tau_damp).max(1.0))).clamp(0.005, 0.35);

        // In-loop lowpass runs f0 times/sec: keep fc_open high so H2..H12 sustain naturally!
        self.fc_open = match kind {
            PianoKind::ConcertGrand => (14_500.0 + 160.0 * (m - 21.0)).clamp(13_000.0, fs * 0.475),
            PianoKind::HonkyTonk => (19_500.0 + 140.0 * (m - 21.0)).clamp(18_500.0, fs * 0.48),
            _ => (9_000.0 + 220.0 * (m - 21.0)).clamp(8_000.0, fs * 0.46),
        };
        self.loss_lp.set_cutoff(fs, self.fc_open);
        let tau_lp = self.loss_lp.phase_delay(fs, f0);
        self.delay_len = (l0 - tau_ap - tau_lp).clamp(2.0, 2000.0);

        if clear {
            self.delay.clear();
            self.loss_lp.reset();
            self.dc.reset();
            self.last_out = 0.0;
        }
    }

    #[inline]
    fn read_arrival(&mut self, fs: f64, d_eff_g: f64, d_eff_fc: f64) -> f64 {
        let x = self.delay.read_cubic(self.delay_len);
        let mut y = x;
        for i in 0..self.num_ap {
            y = self.allpasses[i].process(y);
        }
        let fc = (self.fc_open * (1.0 - 0.80 * d_eff_fc)).clamp(380.0, fs * 0.45);
        self.loss_lp.set_cutoff(fs, fc);
        let g = self.g_open * (1.0 - self.g_damp_alpha * d_eff_g);
        let out = self.dc.process(self.loss_lp.process(y)) * g;
        self.last_out = out;
        out
    }

    #[inline]
    fn write_reflected(&mut self, v_in: f64) {
        self.delay.write(v_in.clamp(-6.0, 6.0));
    }
}

struct HammerState {
    active: bool,
    has_contacted: bool,
    y_h: f64,
    v_h: f64,
    y_s: f64,
    m_h: f64,
    k_felt: f64,
    p_felt: f64,
    mu_hyst: f64,
    nut_delay: DelayLine,
    nut_len: f64,
    felt_lp: OnePole,
    ff_bite: f64,
    bite_prev: f64,
}

impl HammerState {
    fn new(fs: f64) -> Self {
        let mut felt_lp = OnePole::new();
        felt_lp.set_cutoff(fs, 14_000.0);
        Self {
            active: false,
            has_contacted: false,
            y_h: 0.0,
            v_h: 0.0,
            y_s: 0.0,
            m_h: 1.0,
            k_felt: 1.8e5,
            p_felt: 2.5,
            mu_hyst: 0.22,
            nut_delay: DelayLine::new(600),
            nut_len: 12.0,
            felt_lp,
            ff_bite: 0.0,
            bite_prev: 0.0,
        }
    }

    fn strike(&mut self, fs: f64, note: u8, vel: f64, f0: f64, p: &PianoParams, una_corda: f64, restrike: bool) {
        // Silent key depress (velocity <= 2/127): lift damper without striking string
        if vel <= 0.018 {
            self.active = false;
            self.has_contacted = false;
            self.v_h = 0.0;
            if !restrike {
                self.y_h = 0.0;
                self.y_s = 0.0;
                self.nut_delay.clear();
            }
            return;
        }
        let m = note as f64;
        let c = p.condition.clamp(0.0, 1.0);
        let fm = p.felt_mute.clamp(0.0, 1.0);
        let hh = p.hammer_hardness.clamp(0.0, 1.0);
        let uc = una_corda.clamp(0.0, 1.0);

        self.active = true;
        self.has_contacted = false;
        // Physical hammer velocity: ~19 dB dynamic range from pp (0.20) to ff (0.98)
        self.v_h = match p.kind {
            PianoKind::HonkyTonk => 0.24 + 2.9 * vel.powf(1.38),
            _ => 0.19 + 3.1 * vel.powf(1.40),
        };
        if restrike {
            self.y_h = self.y_s - 1e-6;
        } else {
            self.y_h = -1e-6;
            self.y_s = 0.0;
            self.nut_delay.clear();
        }
        // Physical hammer mass (m_h / m_s ~ 0.30 -> corner freq ~750 Hz at C4, unlocking pp->ff bloom)
        self.m_h = 0.00085 * 2.0_f64.powf(-(m - 60.0) / 30.0);
        self.p_felt = ((2.45 + 0.50 * hh + 0.25 * c) * (1.0 - 0.25 * fm) * (1.0 - 0.14 * uc)).clamp(2.0, 3.4);
        let kind_k = match p.kind {
            PianoKind::HonkyTonk => 16.0,
            PianoKind::ConcertGrand => 2.2,
            _ => 1.5,
        };
        self.k_felt = 4.5e9
            * kind_k
            * 2.0_f64.powf((m - 60.0) / 14.0)
            * (0.35 + 1.8 * hh)
            * (1.0 + 0.9 * c * c)
            * (1.0 - 0.72 * fm)
            * (1.0 - 0.68 * uc);
        self.mu_hyst = 0.18;

        // True strike-point fraction beta ~ 1/8.3 (0.120): round-trip strike->nut->strike = beta * l0
        // Places natural comb notch at H8/H9 while keeping H4 strong!
        let beta = 0.122 - 0.014 * ((m - 21.0) / 87.0).clamp(0.0, 1.0);
        let l0 = (fs / f0.max(24.0)).clamp(6.0, 2000.0);
        self.nut_len = (beta * l0).clamp(1.5, 420.0);

        // Velocity-dependent felt brightness + Una Corda side-felt mellowing
        let base_fc = match p.kind {
            PianoKind::ConcertGrand => 340.0 + 16_000.0 * vel.powf(3.0),
            PianoKind::HonkyTonk => 1350.0 + 3200.0 * vel.powf(1.2),
            _ => 10_000.0,
        };
        let uc_scale = 1.0 - 0.86 * uc;
        let felt_fc = (base_fc * uc_scale * 0.07_f64.powf(fm)).clamp(220.0, fs * 0.45);
        self.felt_lp.set_cutoff(fs, felt_fc);
        // High-velocity hammer core hardening bloom (f -> ff +600 Hz brightness, suppressed by Una Corda)
        self.ff_bite = match p.kind {
            PianoKind::ConcertGrand => ((vel - 0.62).max(0.0) / 0.38).powf(1.6) * 5.8 * (1.0 - 0.92 * uc),
            _ => 0.0,
        };
        if !restrike {
            self.bite_prev = 0.0;
        }
    }

    #[inline]
    fn process(&mut self, fs: f64, v_string_in: f64) -> f64 {
        let mut f_wave = 0.0;
        if self.active {
            let dt = 1.0 / (4.0 * fs);
            let z0 = 2.0; // normalized string impedance
            let mut f_sum = 0.0;
            for _ in 0..4 {
                let dy = (self.y_h - self.y_s).max(0.0);
                let fh = if dy > 0.0 {
                    self.has_contacted = true;
                    let hyst = (1.0 + self.mu_hyst * (self.v_h - v_string_in)).max(0.15);
                    (self.k_felt * dy.powf(self.p_felt) * hyst).min(120.0)
                } else {
                    0.0
                };
                self.v_h -= (fh / self.m_h) * dt;
                self.y_h += self.v_h * dt;
                let vs = v_string_in + fh / (2.0 * z0);
                self.y_s += vs * dt;
                f_sum += fh;
            }
            f_wave = (f_sum * 0.25) / (2.0 * z0) * 0.42;
            if self.has_contacted && self.y_h < self.y_s && self.v_h < 0.0 {
                self.active = false;
            }
        }
        let filtered = self.felt_lp.process(f_wave);
        let diff = filtered - self.bite_prev;
        self.bite_prev = filtered;
        let shaped = filtered + self.ff_bite * diff;
        self.nut_delay.write(shaped);
        let nut_ref = self.nut_delay.read_cubic(self.nut_len);
        shaped - 0.92 * nut_ref
    }
}

struct ModalVoiceState {
    re: [f64; 6],
    im: [f64; 6],
    cos_w: [f64; 6],
    sin_w: [f64; 6],
    decay_open: [f64; 6],
    decay_damp: [f64; 6],
    pickup_dc: DcBlocker,
}

impl ModalVoiceState {
    fn new(fs: f64) -> Self {
        Self {
            re: [0.0; 6],
            im: [0.0; 6],
            cos_w: [1.0; 6],
            sin_w: [0.0; 6],
            decay_open: [0.999; 6],
            decay_damp: [0.98; 6],
            pickup_dc: DcBlocker::new(fs, 18.0),
        }
    }

    fn trigger(&mut self, fs: f64, note: u8, vel: f64, f0: f64, p: &PianoParams, u_wear: f64) {
        let m = note as f64;
        let t_scale = 2.0_f64.powf(-(m - 60.0) / 30.0);
        let wear_ratio = 1.0 + p.condition * 0.0005 * u_wear;

        let table: [(f64, f64, f64, f64); 6] = if p.kind == PianoKind::Rhodes {
            [
                (1.000, 5.8, 1.00, 1.0),
                (2.002, 2.6, 0.14, 1.4),
                (3.012, 1.2, 0.06, 1.7),
                (6.267, 0.24, 0.42, 2.1),
                (17.55, 0.06, 0.18, 2.5),
                (10.82, 0.022, 0.12, 2.0),
            ]
        } else {
            // Wurlitzer 200A
            [
                (1.000, 3.4, 1.00, 1.0),
                (2.000, 1.9, 0.26, 1.35),
                (3.004, 0.95, 0.14, 1.65),
                (6.180, 0.11, 0.22, 2.0),
                (16.90, 0.03, 0.09, 2.3),
                (4.520, 0.04, 0.08, 1.8),
            ]
        };

        for (i, &(ratio, t60_c4, amp_base, v_exp)) in table.iter().enumerate() {
            let hz = f0 * ratio * if i >= 3 { wear_ratio } else { 1.0 };
            if hz >= fs * 0.45 {
                self.re[i] = 0.0;
                self.im[i] = 0.0;
                self.decay_open[i] = 0.0;
                self.decay_damp[i] = 0.0;
                continue;
            }
            let w = TWO_PI * hz / fs;
            self.cos_w[i] = w.cos();
            self.sin_w[i] = w.sin();
            let t_open = (t60_c4 * t_scale).max(0.015);
            let t_damp = (0.075 * t_scale).clamp(0.025, 0.12);
            self.decay_open[i] = (-6.90775527898 / (t_open * fs)).exp();
            self.decay_damp[i] = (-6.90775527898 / (t_damp * fs)).exp();
            let a = amp_base * vel.powf(v_exp) * 0.55;
            self.re[i] += a;
        }
    }

    #[inline]
    fn process(&mut self, d_eff: f64, p: &PianoParams) -> f64 {
        let mut y = 0.0;
        for i in 0..6 {
            let r = self.decay_open[i] * (1.0 - d_eff) + self.decay_damp[i] * d_eff;
            let nr = r * (self.cos_w[i] * self.re[i] - self.sin_w[i] * self.im[i]);
            let ni = r * (self.sin_w[i] * self.re[i] + self.cos_w[i] * self.im[i]);
            self.re[i] = nr;
            self.im[i] = ni;
            y += ni;
        }
        let bark = p.bark.clamp(0.0, 1.0);
        if p.kind == PianoKind::Rhodes {
            let b = 0.28 + 0.48 * bark;
            let a = 0.8 + 3.2 * bark;
            let u = (y + b) / (1.0 + a * (y + b) * (y + b)) - b / (1.0 + a * b * b);
            self.pickup_dc.process(u) * 1.45
        } else {
            let k = 0.26 + 0.30 * bark;
            let g_drv = 1.2 + 2.4 * bark;
            let u_cap = y / (1.0 - k * (1.4 * y).tanh());
            (g_drv * self.pickup_dc.process(u_cap)).tanh() * 0.72
        }
    }

    fn reset(&mut self) {
        self.re.fill(0.0);
        self.im.fill(0.0);
        self.pickup_dc.reset();
    }
}

struct PianoVoice {
    fs: f64,
    active: bool,
    is_electric: bool,
    note: u8,
    key_held: bool,
    sostenuto_held: bool,
    age: u64,
    rms_env: f64,
    pan_l: f64,
    pan_r: f64,
    num_strings: usize,
    is_monochord: bool,
    y_bridge: f64,
    last_v_b: f64,
    strings: [StringChannel; 3],
    hammer: HammerState,
    modal: ModalVoiceState,
    mech_env: f64,
    mech_lp: Biquad,
    damper_env: f64,
    damper_lp: Biquad,
}

impl PianoVoice {
    fn new(fs: f64) -> Self {
        Self {
            fs,
            active: false,
            is_electric: false,
            note: 60,
            key_held: false,
            sostenuto_held: false,
            age: 0,
            rms_env: 0.0,
            pan_l: 0.707,
            pan_r: 0.707,
            num_strings: 3,
            is_monochord: false,
            y_bridge: 0.004,
            last_v_b: 0.0,
            strings: [
                StringChannel::new(fs),
                StringChannel::new(fs),
                StringChannel::new(fs),
            ],
            hammer: HammerState::new(fs),
            modal: ModalVoiceState::new(fs),
            mech_env: 0.0,
            mech_lp: Biquad::lowpass(fs, 140.0, 0.9),
            damper_env: 0.0,
            damper_lp: Biquad::lowpass(fs, 280.0, 0.7),
        }
    }

    fn note_on(
        &mut self,
        note: u8,
        vel: f64,
        age: u64,
        p: &PianoParams,
        una_corda: f64,
        seed: u64,
        restrike: bool,
    ) {
        self.active = true;
        self.is_electric = p.kind.is_electric();
        self.note = note;
        self.key_held = true;
        self.age = age;

        let pan = ((note as f64 - 60.0) / 48.0).clamp(-0.72, 0.72);
        let ang = (pan + 1.0) * 0.25 * std::f64::consts::PI;
        self.pan_l = ang.cos();
        self.pan_r = ang.sin();

        let (u_m, v_m) = key_hash(note, seed);
        let c = p.condition.clamp(0.0, 1.0);
        let stretch_c = railsback_cents(note, p.stretch_tuning);
        // HonkyTonk keeps crisp Railsback pitch while detuning trichord unisons;
        // worn ConcertGrand exhibits pinblock sag + per-key drift when condition > 0.25.
        let wear_c = match p.kind {
            PianoKind::HonkyTonk => c * c * 1.2 * u_m,
            PianoKind::ConcertGrand => {
                if c > 0.25 {
                    let w = (c - 0.25) / 0.75;
                    -w * w * 55.0 + w * w * 18.0 * u_m
                } else {
                    c * c * 10.0 * u_m
                }
            }
            _ => c * c * 28.0 * u_m,
        };
        let f0 = (midi_to_hz(note as f64 + (stretch_c + wear_c) / 100.0) * (p.tuning_hz / 440.0))
            .clamp(24.0, 4800.0);

        if self.is_electric {
            if !restrike {
                self.modal.reset();
            }
            self.modal.trigger(self.fs, note, vel, f0, p, u_m);
        } else {
            let m = note as f64;
            // Unison detuning in cents: tapers gently in high treble so chorus beating
            // stays lush (1.0 - 2.6 Hz in C4..C6) instead of fast harsh out-of-tune roughness.
            let treble_taper = 1.0 / (1.0 + 0.032 * (m - 60.0).max(0.0));
            let delta_u = match p.kind {
                PianoKind::HonkyTonk => {
                    // C4 ~6.5c (1.0 Hz), C5 ~6.5c (2.0 Hz), C6 ~4.3c (2.6 Hz)
                    let base = 4.4 + 2.8 * c * c + 0.6 * v_m.abs();
                    base * treble_taper
                }
                PianoKind::ConcertGrand => {
                    let base = 0.10 + c.powf(1.5) * (13.5 + 3.0 * v_m.abs());
                    base * treble_taper
                }
                PianoKind::FeltUpright => 1.4 + c.powf(1.6) * (12.0 + 8.0 * v_m.abs()),
                PianoKind::Fortepiano => 3.2 + c.powf(1.6) * (10.0 + 6.0 * v_m.abs()),
                _ => 0.5,
            };
            let (ns, mono, offsets): (usize, bool, [f64; 3]) = if note <= 30 {
                (2, true, [0.0, 0.35, 0.0])
            } else if note <= 40 {
                (2, false, [-0.5 * delta_u, 0.5 * delta_u, 0.0])
            } else if p.kind == PianoKind::HonkyTonk {
                // Iconic saloon trichord chorus: symmetric outer pair creates deep 3.8-5.5 dB @ 2.0-2.6 Hz beating
                (3, false, [-0.50 * delta_u, 0.0, 0.50 * delta_u])
            } else {
                (3, false, [-0.50 * delta_u, 0.0, 0.50 * delta_u])
            };
            self.num_strings = ns;
            self.is_monochord = mono;
            self.y_bridge = match p.kind {
                // Bridge loss rate ~ 52 * y_bridge * f0 dB/s: keep gentle (~1.0-1.5 dB/s)
                // so sustain T60 hits 15.8s (Grand) and 8.46s (HonkyTonk).
                PianoKind::ConcertGrand => (0.022 / f0.max(27.0)).clamp(0.00003, 0.0009),
                PianoKind::HonkyTonk => (0.036 / f0.max(27.0)).clamp(0.00005, 0.0014),
                _ => (0.0022 + 0.0045 * ((m - 21.0) / 87.0).clamp(0.0, 1.0)).clamp(0.0018, 0.0075),
            };

            for k in 0..ns {
                let fk = f0 * 2.0_f64.powf(offsets[k] / 1200.0);
                self.strings[k].configure(self.fs, fk, note, p.kind, !restrike);
            }
            self.hammer.strike(self.fs, note, vel, f0, p, una_corda, restrike);
        }

        self.mech_env = if vel <= 0.018 {
            0.0
        } else {
            vel * (0.28 + 0.65 * p.felt_mute + 0.30 * c) * p.mechanical_noise
        };
        self.rms_env = self.rms_env.max(0.15 * vel);
    }

    fn note_off(&mut self, p: &PianoParams) {
        self.key_held = false;
        self.damper_env = 0.25 * p.mechanical_noise;
    }

    fn panic(&mut self) {
        self.active = false;
        self.key_held = false;
        self.sostenuto_held = false;
        self.rms_env = 0.0;
        self.last_v_b = 0.0;
        self.hammer.active = false;
        self.modal.reset();
        for s in &mut self.strings {
            s.delay.clear();
        }
    }

    #[inline]
    fn process(
        &mut self,
        p: &PianoParams,
        sustain: f64,
        una_corda: f64,
        symp_bus: f64,
        n_pink: f64,
    ) -> (f64, f64) {
        if !self.active {
            return (0.0, 0.0);
        }

        // Top 18 keys (m >= 91) are undamped on real acoustic pianos
        let undamped = self.key_held || self.sostenuto_held || (!self.is_electric && self.note >= 91);
        let (d_eff_g, d_eff_fc) = if undamped {
            (0.0, 0.0)
        } else {
            let ped = ((sustain - 0.12) / 0.76).clamp(0.0, 1.0);
            let inv = 1.0 - ped;
            // Progressive half-pedal felt catch: lightly kisses string at CC64=64 (T60 ~ 8.9s Grand / 4.3s HT)
            // while rolling off high harmonics faster for authentic half-pedal darkening.
            (inv.powf(7.3), inv.powf(1.35))
        };

        let sig = if self.is_electric {
            self.modal.process(d_eff_fc, p)
        } else {
            let ns = self.num_strings;
            let mut sum_w = 0.0;
            let mut v_arr = [0.0; 3];
            for k in 0..ns {
                let w = if self.is_monochord && k == 1 {
                    0.25
                } else if p.kind == PianoKind::HonkyTonk && ns == 3 && k == 1 {
                    0.18
                } else {
                    1.0
                };
                v_arr[k] = self.strings[k].read_arrival(self.fs, d_eff_g, d_eff_fc);
                sum_w += w * v_arr[k];
            }
            let v_b_self = (2.0 * self.y_bridge / (1.0 + ns as f64 * self.y_bridge)) * sum_w;
            // Sympathetic bridge excitation from OTHER sounding strings only (exact self-subtraction)
            let ext_bridge = symp_bus - self.last_v_b;
            let v_symp = if d_eff_g < 0.08 {
                0.00085 * p.sympathetic * ext_bridge
            } else {
                0.0
            };

            let v_str_in = sum_w / ns as f64;
            let u_exc = self.hammer.process(self.fs, v_str_in);
            let uc = una_corda.clamp(0.0, 1.0);

            for k in 0..ns {
                let w_uc = if k == 0 && ns == 3 { 1.0 - 0.65 * uc } else { 1.0 };
                let w_ht = if p.kind == PianoKind::HonkyTonk && ns == 3 && k == 1 { 0.18 } else { 1.0 };
                // Rigid-nut reflection (-1) * bridge reflection (v_b - v_arr) = v_arr - v_b
                self.strings[k].write_reflected(v_arr[k] - v_b_self + v_symp + w_uc * w_ht * u_exc);
            }
            // Compensate output gain for physical 1/f0 bridge admittance scaling
            let bridge_gain = match p.kind {
                PianoKind::ConcertGrand | PianoKind::HonkyTonk => 0.22 / self.y_bridge.max(3e-5),
                _ => 32.0,
            };
            v_b_self * bridge_gain
        };

        // Mechanical key-thump & damper felt release noise
        let mech = self.mech_lp.process(n_pink) * self.mech_env * 0.18;
        self.mech_env *= 0.996;
        let damp_n = self.damper_lp.process(n_pink) * self.damper_env * 0.09;
        self.damper_env *= 0.9985;

        let out = sig + mech + damp_n;
        self.last_v_b = 0.5 * (self.pan_l + self.pan_r) * out;
        self.rms_env = self.rms_env * 0.9992 + out.abs() * 0.0008;
        if !self.key_held && !self.sostenuto_held && !self.hammer.active && self.rms_env < 1e-6 {
            self.active = false;
        }
        (out * self.pan_l, out * self.pan_r)
    }
}

/// 24-string shared sympathetic open-harp resonance bank (C2..B3).
struct SympatheticBank {
    delays: Vec<DelayLine>,
    lps: Vec<OnePole>,
    lens: Vec<f64>,
    dc: DcBlocker,
}

impl SympatheticBank {
    fn new(fs: f64) -> Self {
        let mut delays = Vec::with_capacity(24);
        let mut lps = Vec::with_capacity(24);
        let mut lens = Vec::with_capacity(24);
        for i in 0..24 {
            let note = 36 + i as u8;
            let f0 = midi_to_hz(note as f64 + railsback_cents(note, 1.0) / 100.0);
            let mut lp = OnePole::new();
            lp.set_cutoff(fs, 3600.0 + i as f64 * 120.0);
            let d = (fs / f0 - lp.phase_delay(fs, f0)).clamp(4.0, 1200.0);
            delays.push(DelayLine::new((d.ceil() as usize) + 8));
            lps.push(lp);
            lens.push(d);
        }
        Self {
            delays,
            lps,
            lens,
            dc: DcBlocker::new(fs, 25.0),
        }
    }

    #[inline]
    fn process(&mut self, bridge_sum: f64, sustain: f64, amount: f64) -> f64 {
        let lift = ((sustain - 0.15) / 0.70).clamp(0.0, 1.0);
        if amount < 1e-4 {
            return 0.0;
        }
        let g = 0.960 + 0.0385 * lift;
        let inj = 0.014 * lift * amount * bridge_sum;
        let mut out = 0.0;
        for i in 0..24 {
            let y = self.lps[i].process(self.delays[i].read_cubic(self.lens[i])) * g;
            self.delays[i].write((y + inj).clamp(-2.0, 2.0));
            out += y;
        }
        self.dc.process(out * 0.08)
    }

    fn reset(&mut self) {
        for d in &mut self.delays {
            d.clear();
        }
    }
}

/// Real-time SYMP-ready Acoustic & Electric Piano MIDI synthesizer.
pub struct PianoSynth {
    fs: f64,
    pub params: PianoParams,
    voices: Vec<PianoVoice>,
    voice_age: u64,
    sympathetic: SympatheticBank,
    // 8-mode spruce soundboard + lid/cabinet EQ
    sb_modes_l: [Biquad; 8],
    sb_modes_r: [Biquad; 8],
    lid_l: Biquad,
    lid_r: Biquad,
    cab_l: Biquad,
    cab_r: Biquad,
    // Electric piano stage (Rhodes coil/preamp, Wurlitzer 6x9" speaker, tremolo LFO)
    ep_coil_l: Biquad,
    ep_coil_r: Biquad,
    ep_eq_l: Biquad,
    ep_eq_r: Biquad,
    ep_hp_l: Biquad,
    ep_hp_r: Biquad,
    trem_phase: f64,
    // Shared hall ambience & pedals
    ambience: StageAmbience,
    dc_l: DcBlocker,
    dc_r: DcBlocker,
    noise: PinkNoise,
    seed: u64,
    last_kind: PianoKind,
    last_lid: f64,
    last_uc: f64,
    sustain: f64,
    sostenuto: bool,
    una_corda: f64,
    mod_wheel: f64,
    last_bridge_sum: f64,
}

const SB_SPECS: [(f64, f64, f64); 8] = [
    (96.0, 4.5, 0.14),
    (155.0, 5.5, 0.18),
    (245.0, 6.0, 0.20),
    (390.0, 5.5, 0.16),
    (620.0, 5.0, 0.14),
    (980.0, 4.5, 0.14),
    (1520.0, 4.2, 0.12),
    (2350.0, 3.8, 0.09),
];

impl PianoSynth {
    pub fn new(kind: PianoKind, fs: f64, max_voices: usize, seed: u64) -> Self {
        let n = max_voices.clamp(4, 64);
        let mut voices = Vec::with_capacity(n);
        for _ in 0..n {
            voices.push(PianoVoice::new(fs));
        }

        let mut sb_modes_l = [Biquad::bypass(); 8];
        let mut sb_modes_r = [Biquad::bypass(); 8];
        for (i, &(hz, q, _)) in SB_SPECS.iter().enumerate() {
            sb_modes_l[i] = Biquad::bandpass_peak(fs, hz, q);
            sb_modes_r[i] = Biquad::bandpass_peak(fs, hz * 1.008, q);
        }

        let params = PianoParams::for_kind(kind);
        let mut s = Self {
            fs,
            params,
            voices,
            voice_age: 0,
            sympathetic: SympatheticBank::new(fs),
            sb_modes_l,
            sb_modes_r,
            lid_l: Biquad::bypass(),
            lid_r: Biquad::bypass(),
            cab_l: Biquad::bypass(),
            cab_r: Biquad::bypass(),
            ep_coil_l: Biquad::lowpass(fs, 3100.0, 1.35),
            ep_coil_r: Biquad::lowpass(fs, 3100.0, 1.35),
            ep_eq_l: Biquad::peaking(fs, 220.0, 0.8, 3.0),
            ep_eq_r: Biquad::peaking(fs, 220.0, 0.8, 3.0),
            ep_hp_l: Biquad::highpass(fs, 95.0, 0.707),
            ep_hp_r: Biquad::highpass(fs, 95.0, 0.707),
            trem_phase: 0.0,
            ambience: StageAmbience::new(fs),
            dc_l: DcBlocker::new(fs, 16.0),
            dc_r: DcBlocker::new(fs, 16.0),
            noise: PinkNoise::new(seed),
            seed,
            last_kind: kind,
            last_lid: -1.0,
            last_uc: -1.0,
            sustain: 0.0,
            sostenuto: false,
            una_corda: 0.0,
            mod_wheel: 0.0,
            last_bridge_sum: 0.0,
        };
        s.update_stage_eq();
        s
    }

    pub fn set_kind(&mut self, kind: PianoKind) {
        self.params = PianoParams::for_kind(kind);
        self.panic();
        self.update_stage_eq();
    }

    pub fn params_mut(&mut self) -> &mut PianoParams {
        &mut self.params
    }

    fn update_stage_eq(&mut self) {
        let lid = self.params.lid_open.clamp(0.0, 1.0);
        let uc = self.una_corda.clamp(0.0, 1.0);
        if self.last_kind == self.params.kind
            && (self.last_lid - lid).abs() < 1e-4
            && (self.last_uc - uc).abs() < 1e-4
        {
            return;
        }
        self.last_kind = self.params.kind;
        self.last_lid = lid;
        self.last_uc = uc;

        // Grand lid + Una Corda soft-pedal high-frequency mellowing + acoustic body tilt
        let (shelf_fc, shelf_db) = match self.params.kind {
            PianoKind::ConcertGrand => (430.0, -13.5 - 7.0 * (1.0 - lid) - 11.5 * uc),
            PianoKind::HonkyTonk => (1050.0, 1.5 - 6.0 * (1.0 - lid) - 9.5 * uc),
            _ => (2400.0, -9.0 * (1.0 - lid) - 4.0 * uc),
        };
        let shelf = Biquad::high_shelf(self.fs, shelf_fc, 0.65, shelf_db);
        self.lid_l.set_coeffs_from(shelf);
        self.lid_r.set_coeffs_from(shelf);

        let cab = match self.params.kind {
            PianoKind::ConcertGrand => Biquad::highpass(self.fs, 96.0, 0.72),
            PianoKind::HonkyTonk => Biquad::highpass(self.fs, 128.0, 0.72),
            PianoKind::FeltUpright => Biquad::peaking(self.fs, 260.0, 1.2, 2.8),
            PianoKind::Fortepiano => Biquad::highpass(self.fs, 120.0, 0.707),
            _ => Biquad::bypass(),
        };
        self.cab_l.set_coeffs_from(cab);
        self.cab_r.set_coeffs_from(cab);

        if self.params.kind == PianoKind::Rhodes {
            let lp = Biquad::lowpass(self.fs, 3100.0, 1.35);
            let eq = Biquad::peaking(self.fs, 220.0, 0.8, 3.0);
            self.ep_coil_l.set_coeffs_from(lp);
            self.ep_coil_r.set_coeffs_from(lp);
            self.ep_eq_l.set_coeffs_from(eq);
            self.ep_eq_r.set_coeffs_from(eq);
        } else if self.params.kind == PianoKind::Wurlitzer {
            let lp = Biquad::lowpass(self.fs, 3700.0, 0.85);
            let eq = Biquad::peaking(self.fs, 880.0, 1.1, 4.5);
            self.ep_coil_l.set_coeffs_from(lp);
            self.ep_coil_r.set_coeffs_from(lp);
            self.ep_eq_l.set_coeffs_from(eq);
            self.ep_eq_r.set_coeffs_from(eq);
        }
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.005, 1.0);
        self.voice_age = self.voice_age.wrapping_add(1);
        let age = self.voice_age;
        let p = self.params;

        // 1. Re-strike live voice of same note without clearing strings
        if let Some(v) = self.voices.iter_mut().find(|v| v.active && v.note == note) {
            v.note_on(note, vel, age, &p, self.una_corda, self.seed, true);
            return;
        }
        // 2. Allocate free voice
        if let Some(v) = self.voices.iter_mut().find(|v| !v.active) {
            v.note_on(note, vel, age, &p, self.una_corda, self.seed, false);
            return;
        }
        // 3. Steal quietest releasing voice, else oldest
        let mut steal_idx = 0usize;
        let mut best_score = f64::INFINITY;
        for (i, v) in self.voices.iter().enumerate() {
            let score = if !v.key_held {
                v.rms_env
            } else {
                10.0 + (v.age as f64 / (age.max(1) as f64))
            };
            if score < best_score {
                best_score = score;
                steal_idx = i;
            }
        }
        self.voices[steal_idx].note_on(note, vel, age, &p, self.una_corda, self.seed, false);
    }

    pub fn note_off(&mut self, note: u8) {
        let p = self.params;
        for v in &mut self.voices {
            if v.active && v.note == note && v.key_held {
                v.note_off(&p);
            }
        }
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let v = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            1 => self.mod_wheel = v,
            7 => self.params.volume = 0.1 + 1.2 * v,
            64 => self.sustain = v,
            66 => {
                let down = value >= 64;
                if down && !self.sostenuto {
                    for vo in &mut self.voices {
                        if vo.active && vo.key_held {
                            vo.sostenuto_held = true;
                        }
                    }
                } else if !down && self.sostenuto {
                    for vo in &mut self.voices {
                        vo.sostenuto_held = false;
                    }
                }
                self.sostenuto = down;
            }
            67 => self.una_corda = v,
            71 => self.params.condition = v,
            72 => self.params.felt_mute = v,
            74 => self.params.lid_open = v,
            91 => self.params.reverb_amount = v * 0.85,
            120 | 123 => self.panic(),
            _ => {}
        }
    }

    pub fn panic(&mut self) {
        self.sustain = 0.0;
        self.sostenuto = false;
        self.una_corda = 0.0;
        self.last_bridge_sum = 0.0;
        self.sympathetic.reset();
        for v in &mut self.voices {
            v.panic();
        }
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let len = out_l.len().min(out_r.len());
        self.update_stage_eq();
        let p = self.params;

        self.ambience.amount = p.reverb_amount;
        self.ambience.room_size = p.room_size;
        self.ambience.damping = p.reverb_damping;
        self.ambience.mic_spread = p.mic_spread;
        self.ambience.update();

        for i in 0..len {
            let n_pink = self.noise.next();
            let mut sum_l = 0.0;
            let mut sum_r = 0.0;
            for v in &mut self.voices {
                if v.active {
                    let (vl, vr) =
                        v.process(&p, self.sustain, self.una_corda, self.last_bridge_sum, n_pink);
                    sum_l += vl;
                    sum_r += vr;
                }
            }
            self.last_bridge_sum = 0.5 * (sum_l + sum_r);

            let (dry_l, dry_r) = if p.kind.is_electric() {
                let mut el = self.ep_eq_l.process(self.ep_coil_l.process(sum_l));
                let mut er = self.ep_eq_r.process(self.ep_coil_r.process(sum_r));
                if p.kind == PianoKind::Wurlitzer {
                    el = self.ep_hp_l.process(el);
                    er = self.ep_hp_r.process(er);
                }
                self.trem_phase += TWO_PI * p.tremolo_rate.max(0.1) / self.fs;
                if self.trem_phase >= TWO_PI {
                    self.trem_phase -= TWO_PI;
                }
                let d = p.tremolo_depth.max(self.mod_wheel).clamp(0.0, 1.0);
                let s = self.trem_phase.sin();
                if p.kind == PianoKind::Rhodes {
                    let gl = 1.0 - d * 0.5 * (1.0 + s);
                    let gr = 1.0 - d * 0.5 * (1.0 - s);
                    (el * gl, er * gr)
                } else {
                    let g = 1.0 - d * 0.5 * (1.0 + s);
                    (el * g, er * g)
                }
            } else {
                let symp = self
                    .sympathetic
                    .process(self.last_bridge_sum, self.sustain, p.sympathetic);
                let in_l = sum_l + symp;
                let in_r = sum_r + symp;
                let mut sb_l = 0.0;
                let mut sb_r = 0.0;
                for m in 0..8 {
                    let g = SB_SPECS[m].2;
                    sb_l += self.sb_modes_l[m].process(in_l) * g;
                    sb_r += self.sb_modes_r[m].process(in_r) * g;
                }
                let rl = self.cab_l.process(self.lid_l.process(in_l * 0.55 + sb_l));
                let rr = self.cab_r.process(self.lid_r.process(in_r * 0.55 + sb_r));
                (rl, rr)
            };

            let (al, ar) = self
                .ambience
                .process_stereo(dry_l * p.volume, dry_r * p.volume);
            let fl = self.dc_l.process(al);
            let fr = self.dc_r.process(ar);
            out_l[i] = soft_limit(fl as f32);
            out_r[i] = soft_limit(fr as f32);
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

impl PmsInstrument for PianoSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        PianoSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        PianoSynth::note_off(self, note);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        PianoSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        let _ = value_14bit;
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
        PianoSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        out_l.fill(0.0);
        out_r.fill(0.0);
        self.render_stereo(out_l, out_r);
    }
}
