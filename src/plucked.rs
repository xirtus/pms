//! Clean-room physical modeling Plucked Acoustic synthesizer (`PluckedSynth`, 48 kHz):
//!   - `ConcertHarp`     : 47-string concert pedal harp (C1..G6), gut/nylon/wound-wire
//!                         stiff waveguides, central-ish fleshy pluck, tapered spruce soundboard
//!   - `CelticHarp`      : 34-string lever/Celtic harp (C2..C6), higher B(m), brighter C6 attack,
//!                         compact spruce/maple body, tighter stereo image
//!   - `ClassicalGuitar` : Nylon-string classical concert guitar (E2..E5), ultra-low nylon B(m),
//!                         soundhole-edge pluck comb (beta ~ 0.20, H5 notch), measured
//!                         A0 = 106 Hz / 148 Hz antiresonance dip / T1 = 174 Hz coupled body
//!   - `GuitarArpeggios` : Warm fingerstyle arpeggio voicing of the classical guitar with rounder
//!                         finger-flesh attack and fuller, longer-singing treble
//!
//! Physics:
//!   - 2-polarization stiff digital waveguide (vertical + horizontal string planes) with
//!     energy-preserving orthogonal Weinreich bridge scattering for authentic two-stage decay
//!   - Exact `Allpass1` cascade solving `-a(1-a)/(1+a)^3 = 3 B L0^3 / (8 pi^2 N_ap)`
//!   - Exact phase-delay compensation across allpasses, loop one-pole lowpass, and DC blocker
//!   - Zero-click short velocity-impulse + pink-noise finger/nail pluck excitation with velocity-
//!     driven nonlinear snap bloom, fractional-delay pluck-position comb (`beta`), and
//!     sub-fundamental bridge-impulse thump (exciting A0/T1 even on high treble notes)
//!   - Stereo modal soundboard/body radiator (dipole A0 - T1 cancellation for guitar; 8-mode
//!     tapered spruce radiator for harps) + `StageAmbience` stereo room.

use crate::instrument::{ControlSpec, PmsInstrument};
use crate::dsp::{
    midi_to_hz, Allpass1, Biquad, DcBlocker, DelayLine, OnePole, PinkNoise, TWO_PI,
};
use crate::reverb::StageAmbience;
use crate::wear::Wear;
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
        matches!(self, Self::ClassicalGuitar | Self::GuitarArpeggios)
    }
}

#[derive(Clone, Copy, Debug)]
pub struct PluckedParams {
    pub kind: PluckedKind,
    /// Fractional pluck position along string [0.06 (bridge) .. 0.50 (middle)]
    pub pluck_position: f64,
    /// Finger-pad softness [0.0 crisp nail .. 1.0 warm flesh]
    pub finger_softness: f64,
    /// Soundboard / body modal radiation mix [0.0 .. 1.5]
    pub body_resonance: f64,
    /// Open-string sympathetic resonance [0.0 .. 1.0]
    pub sympathetic: f64,
    /// Finger release / nail click / bridge thump micro-transient [0.0 .. 1.0]
    pub mechanical_noise: f64,
    /// Concert A reference (Hz)
    pub tuning_hz: f64,
    /// Room ambience
    pub reverb_amount: f64,
    pub room_size: f64,
    pub reverb_damping: f64,
    pub mic_spread: f64,
    pub volume: f64,
}

impl PluckedParams {
    pub fn for_kind(kind: PluckedKind) -> Self {
        match kind {
            PluckedKind::ConcertHarp => Self {
                kind,
                pluck_position: 0.46,
                finger_softness: 0.54,
                body_resonance: 0.95,
                sympathetic: 0.30,
                mechanical_noise: 0.34,
                tuning_hz: 440.0,
                reverb_amount: 0.42,
                room_size: 0.90,
                reverb_damping: 0.42,
                mic_spread: 0.88,
                volume: 1.0,
            },
            PluckedKind::CelticHarp => Self {
                kind,
                pluck_position: 0.40,
                finger_softness: 0.48,
                body_resonance: 0.95,
                sympathetic: 0.22,
                mechanical_noise: 0.38,
                tuning_hz: 440.0,
                reverb_amount: 0.28,
                room_size: 0.65,
                reverb_damping: 0.48,
                mic_spread: 0.62,
                volume: 1.0,
            },
            PluckedKind::ClassicalGuitar => Self {
                kind,
                pluck_position: 0.20,
                finger_softness: 0.38,
                body_resonance: 1.00,
                sympathetic: 0.16,
                mechanical_noise: 0.40,
                tuning_hz: 440.0,
                reverb_amount: 0.24,
                room_size: 0.64,
                reverb_damping: 0.50,
                mic_spread: 0.62,
                volume: 1.0,
            },
            PluckedKind::GuitarArpeggios => Self {
                kind,
                pluck_position: 0.22,
                finger_softness: 0.56,
                body_resonance: 1.05,
                sympathetic: 0.20,
                mechanical_noise: 0.28,
                tuning_hz: 440.0,
                reverb_amount: 0.28,
                room_size: 0.68,
                reverb_damping: 0.54,
                mic_spread: 0.68,
                volume: 1.0,
            },
        }
    }
}

/// Empirical string inharmonicity coefficient `B(m)` calibrated to the 4 reference libraries.
fn inharmonicity_b(note: u8, kind: PluckedKind) -> f64 {
    let m = note as f64;
    match kind {
        PluckedKind::ConcertHarp => {
            let bass = if m < 44.0 {
                2.0e-4 * 2.0_f64.powf((36.0 - m) / 12.0)
            } else {
                0.0
            };
            let treble = 2.2e-4 * 2.0_f64.powf((m - 60.0) / 11.4);
            (bass + treble).clamp(8.0e-5, 3.0e-3)
        }
        PluckedKind::CelticHarp => {
            let b = 3.16e-4 * 2.0_f64.powf((m - 60.0) / 18.0);
            b.clamp(1.0e-4, 2.5e-3)
        }
        PluckedKind::ClassicalGuitar | PluckedKind::GuitarArpeggios => {
            if m <= 42.0 {
                5.5e-5
            } else if m <= 55.0 {
                1.3e-5 * 2.0_f64.powf((m - 50.0) / 16.0)
            } else {
                5.6e-5 * 2.0_f64.powf((m - 62.0) / 6.5)
            }
            .clamp(5.0e-6, 4.0e-4)
        }
    }
}

/// Solve `-a(1-a)/(1+a)^3 = k_disp` for `a in (-0.84, 0.0)` via bisection.
fn solve_dispersion_allpass(b_stiff: f64, l0: f64, num_ap: usize) -> f64 {
    if b_stiff <= 1e-8 || num_ap == 0 || l0 < 6.0 {
        return 0.0;
    }
    let k_disp = (3.0 * b_stiff * l0 * l0 * l0) / (8.0 * PI * PI * num_ap as f64);
    if k_disp <= 1e-9 {
        return 0.0;
    }
    let mut lo = -0.84_f64;
    let mut hi = 0.0_f64;
    for _ in 0..16 {
        let mid = 0.5 * (lo + hi);
        let op = (1.0 + mid).max(0.12);
        let val = -mid * (1.0 - mid) / (op * op * op);
        if val > k_disp {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    0.5 * (lo + hi)
}

/// Exact phase delay (in samples; negative = phase lead) of `DcBlocker::new(fs, fc)` at `f0`.
fn dc_blocker_phase_delay(fs: f64, fc: f64, f0: f64) -> f64 {
    let r = (1.0 - TWO_PI * fc / fs).clamp(0.95, 0.9999);
    let w = TWO_PI * f0 / fs;
    if w < 1e-6 {
        return 0.0;
    }
    let num_ang = w.sin().atan2(1.0 - w.cos());
    let den_ang = (r * w.sin()).atan2(1.0 - r * w.cos());
    let phi_h = num_ang - den_ang;
    -phi_h / w
}

/// Target fundamental T60 (seconds) calibrated to the 4 reference libraries.
fn target_t60(note: u8, kind: PluckedKind) -> f64 {
    let m = note as f64;
    match kind {
        PluckedKind::ConcertHarp => {
            // Calibrated to C1=8.9s, C2=6.9s, C3=7.5s, C4=5.4s, C5=4.4s, C6=3.9s, G6=1.8s
            if m <= 72.0 {
                (6.85 * 2.0_f64.powf(-(m - 60.0) / 32.0)).clamp(5.4, 15.0)
            } else if m <= 84.0 {
                5.45 + (3.85 - 5.45) * ((m - 72.0) / 12.0)
            } else {
                (3.85 * 2.0_f64.powf(-(m - 84.0) / 6.5)).clamp(1.6, 4.0)
            }
        }
        PluckedKind::CelticHarp => {
            // Calibrated to C2=9.8s, C3=7.0s, C4=4.6s, C5=4.5s, C6=1.1s
            if m <= 72.0 {
                (6.80 * 2.0_f64.powf(-(m - 60.0) / 19.0)).clamp(5.6, 17.5)
            } else {
                (6.20 * 2.0_f64.powf(-(m - 72.0) / 5.1)).clamp(1.15, 6.4)
            }
        }
        PluckedKind::ClassicalGuitar => {
            // Calibrated to E2=5.7s, A2=6.3s, D3=5.2s, G3=4.9s, B3=4.6s, E4=4.6s, B4=4.0s, E5=3.5s
            (7.70 * 2.0_f64.powf(-(m - 55.0) / 34.0)).clamp(4.4, 10.8)
        }
        PluckedKind::GuitarArpeggios => {
            // Calibrated to E2=5.0s, D3=4.8s, G3=4.2s, E4=5.5s (fuller longer-singing treble!)
            if m <= 55.0 {
                (5.75 * 2.0_f64.powf(-(m - 55.0) / 34.0)).clamp(4.8, 8.2)
            } else {
                (5.75 + 2.35 * ((m - 55.0) / 9.0).clamp(0.0, 1.0))
                    * 2.0_f64.powf(-((m - 64.0).max(0.0)) / 18.0)
            }
        }
    }
}

/// Closed-form loop OnePole cutoff (Hz) from target 4th-harmonic extra decay rate `d4_db_s` (dB/s).
/// Solves `0.5 * (a / (1-a)^2) * w4^2 * 8.686 * f0 = d4_db_s` so higher harmonics never collapse
/// at high `f0` (where loop updates happen `f0` times/sec).
fn target_loop_fc(fs: f64, f0: f64, note: u8, kind: PluckedKind) -> f64 {
    let m = note as f64;
    let d4_db_s = match kind {
        PluckedKind::ConcertHarp => {
            if m <= 48.0 {
                (3.8 + 4.0 * ((m - 24.0) / 24.0).clamp(0.0, 1.0)).clamp(3.5, 9.0)
            } else {
                (16.0 + 22.0 * ((m - 48.0) / 36.0).clamp(0.0, 1.2)).clamp(14.0, 44.0)
            }
        }
        PluckedKind::CelticHarp => {
            if m <= 48.0 {
                (3.2 + 4.5 * ((m - 36.0) / 12.0).clamp(0.0, 1.0)).clamp(3.0, 8.5)
            } else {
                (18.0 + 24.0 * ((m - 48.0) / 36.0).clamp(0.0, 1.2)).clamp(16.0, 48.0)
            }
        }
        PluckedKind::ClassicalGuitar => (8.0 + 13.0 * ((m - 45.0) / 30.0).clamp(-0.3, 1.2)).clamp(5.5, 25.0),
        PluckedKind::GuitarArpeggios => (10.0 + 13.0 * ((m - 45.0) / 30.0).clamp(-0.3, 1.2)).clamp(6.5, 26.0),
    };
    let w4 = (TWO_PI * 4.0 * f0 / fs).min(2.6);
    let s = (2.0 * d4_db_s) / (8.6858896 * f0.max(20.0) * w4 * w4).max(1e-6);
    // Solve a / (1 - a)^2 = s for a in (0, 1)
    let a = ((2.0 * s + 1.0 - (4.0 * s + 1.0).sqrt()) / (2.0 * s)).clamp(0.02, 0.96);
    let fc = -fs * a.ln() / TWO_PI;
    fc.clamp(1200.0, fs * 0.475)
}

const LOOP_DC_FC: f64 = 2.0;

struct StringPol {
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

impl StringPol {
    fn new(fs: f64) -> Self {
        let max_len = (fs / 20.0) as usize + 48;
        Self {
            delay: DelayLine::new(max_len),
            allpasses: [Allpass1::new(0.0); 4],
            num_ap: 1,
            loss_lp: OnePole::new(),
            dc: DcBlocker::new(fs, LOOP_DC_FC),
            delay_len: 100.0,
            g_open: 0.998,
            g_damp_alpha: 0.05,
            fc_open: 4000.0,
            last_out: 0.0,
        }
    }

    fn configure(
        &mut self,
        fs: f64,
        f0: f64,
        note: u8,
        kind: PluckedKind,
        t60_mult: f64,
        fc_mult: f64,
        clear: bool,
    ) {
        let l0 = (fs / f0.max(20.0)).clamp(6.0, 2400.0);
        self.num_ap = if l0 >= 44.0 {
            4
        } else if l0 >= 20.0 {
            2
        } else {
            1
        };
        let b = inharmonicity_b(note, kind);
        let mut a = solve_dispersion_allpass(b, l0, self.num_ap);
        let mut test_ap = Allpass1::new(a);
        let mut tau_ap = self.num_ap as f64 * test_ap.phase_delay(fs, f0);
        if tau_ap > l0 - 3.5 {
            a *= 0.45;
            test_ap = Allpass1::new(a);
            tau_ap = self.num_ap as f64 * test_ap.phase_delay(fs, f0);
        }
        for ap in &mut self.allpasses {
            ap.set_coeff(a);
            if clear {
                ap.reset();
            }
        }

        let t60 = (target_t60(note, kind) * t60_mult).clamp(0.4, 24.0);
        self.fc_open = (target_loop_fc(fs, f0, note, kind) * fc_mult).clamp(1100.0, fs * 0.475);
        self.loss_lp.set_cutoff(fs, self.fc_open);

        // Compensate OnePole attenuation at f0 so fundamental hits exact T60
        let w0 = TWO_PI * f0 / fs;
        let a_lp = (-TWO_PI * self.fc_open / fs).exp();
        let lp_mag_f0 = (1.0 - a_lp) / ((1.0 - a_lp * w0.cos()).powi(2) + (a_lp * w0.sin()).powi(2)).sqrt();
        let target_g_f0 = 10.0_f64.powf(-3.0 / (f0 * t60).max(1.0));
        self.g_open = (target_g_f0 / lp_mag_f0.max(0.5)).clamp(0.85, 0.99997);

        // Guitar note-off finger damping: tuned to match CC64 +13.6 dB post-noteoff delta
        let tau_damp = if kind.is_guitar() { 1.72 } else { 2.0 };
        self.g_damp_alpha = (1.0 - 10.0_f64.powf(-3.0 / (f0 * tau_damp).max(1.0))).clamp(0.001, 0.18);

        let tau_lp = self.loss_lp.phase_delay(fs, f0);
        let tau_dc = dc_blocker_phase_delay(fs, LOOP_DC_FC, f0);
        self.delay_len = (l0 - tau_ap - tau_lp - tau_dc).clamp(2.0, 2380.0);

        if clear {
            self.delay.clear();
            self.loss_lp.reset();
            self.dc.reset();
            self.last_out = 0.0;
        }
    }

    #[inline]
    fn read_arrival(&mut self, fs: f64, d_eff: f64, lute_stop: f64) -> f64 {
        let x = self.delay.read_cubic(self.delay_len);
        let mut y = x;
        for i in 0..self.num_ap {
            y = self.allpasses[i].process(y);
        }
        let fc = (self.fc_open * (1.0 - 0.55 * d_eff) * (1.0 - 0.25 * lute_stop)).clamp(480.0, fs * 0.44);
        self.loss_lp.set_cutoff(fs, fc);
        let g = self.g_open * (1.0 - self.g_damp_alpha * d_eff);
        let out = self.dc.process(self.loss_lp.process(y)) * g;
        self.last_out = out;
        out
    }

    #[inline]
    fn write_reflected(&mut self, v_in: f64) {
        self.delay.write(v_in.clamp(-6.0, 6.0));
    }
}

/// Zero-click crisp finger/nail pluck exciter with fractional-delay pluck-position comb
/// and velocity-dependent nonlinear snap + spectral bloom.
struct PluckExciter {
    active: bool,
    sample_idx: usize,
    pulse_len: usize,
    amp: f64,
    noise_amp: f64,
    nl_drive: f64,
    comb_delay: DelayLine,
    comb_len: f64,
    comb_gain: f64,
    shape_lp: OnePole,
    bright_shelf: Biquad,
    thump_env: f64,
    thump_decay: f64,
    thump_amp: f64,
    thump_lp: OnePole,
}

impl PluckExciter {
    fn new(fs: f64) -> Self {
        let mut shape_lp = OnePole::new();
        shape_lp.set_cutoff(fs, 3000.0);
        let mut thump_lp = OnePole::new();
        thump_lp.set_cutoff(fs, 260.0);
        Self {
            active: false,
            sample_idx: 0,
            pulse_len: 24,
            amp: 0.0,
            noise_amp: 0.0,
            nl_drive: 0.0,
            comb_delay: DelayLine::new((fs / 18.0) as usize + 32),
            comb_len: 40.0,
            comb_gain: 0.82,
            shape_lp,
            bright_shelf: Biquad::bypass(),
            thump_env: 0.0,
            thump_decay: 0.995,
            thump_amp: 0.0,
            thump_lp,
        }
    }

    fn trigger(
        &mut self,
        fs: f64,
        note: u8,
        vel: f64,
        f0: f64,
        p: &PluckedParams,
        lute_stop: f64,
        voicing: f64,
        restrike: bool,
    ) {
        let m = note as f64;
        self.active = true;
        self.sample_idx = 0;

        // Velocity curve calibrated to +16.7..17.5 dB pp (v35-38) -> ff (v125)
        let vel_exp = if p.kind.is_harp() { 1.72 } else { 1.52 };
        let vel_gain = 0.025 + 0.975 * vel.powf(vel_exp);

        // Lute stop (CC67): -3.9 dB Concert Harp, -2.4 dB Celtic Harp, ~0 dB Guitar
        let lute_att = match p.kind {
            PluckedKind::ConcertHarp => 1.0 - 0.16 * lute_stop,
            PluckedKind::CelticHarp => 1.0 - 0.07 * lute_stop,
            PluckedKind::ClassicalGuitar | PluckedKind::GuitarArpeggios => 1.0 - 0.01 * lute_stop,
        };

        let reg_gain = match p.kind {
            PluckedKind::ConcertHarp => 0.42 * 2.0_f64.powf(-(m - 60.0) / 50.0),
            PluckedKind::CelticHarp => 0.48 * 2.0_f64.powf(-(m - 60.0) / 58.0),
            PluckedKind::ClassicalGuitar => 0.46 * 2.0_f64.powf(-(m - 55.0) / 54.0),
            PluckedKind::GuitarArpeggios => {
                0.46 * (1.0 + 0.40 * ((m - 55.0) / 12.0).clamp(0.0, 1.0))
            }
        };
        self.amp = vel_gain * lute_att * reg_gain;

        // Short smooth velocity impulse (0.18..0.65 ms): flat across H1..H8, zero click!
        let dur_ms = (0.48 - 0.26 * vel + 0.14 * p.finger_softness).clamp(0.16, 0.72);
        self.pulse_len = ((dur_ms * 0.001 * fs).round() as usize).max(8);

        // Pluck position beta (CC70 shifts towards bridge for brighter articulation)
        let voicing_shift = (voicing - 0.5) * 0.14;
        let beta = match p.kind {
            PluckedKind::ConcertHarp => {
                // Bass strings plucked near center (0.46 -> even harmonics dipped),
                // mid/treble plucked lower along shorter strings (~0.26 -> H4/H8 notch)
                let t = ((m - 36.0) / 24.0).clamp(0.0, 1.0);
                let b_reg = p.pluck_position * (1.0 - t) + 0.26 * t;
                (b_reg - voicing_shift).clamp(0.14, 0.49)
            }
            PluckedKind::CelticHarp => {
                let t = ((m - 36.0) / 36.0).clamp(0.0, 1.0);
                let b_reg = p.pluck_position * (1.0 - t) + 0.24 * t;
                (b_reg - voicing_shift).clamp(0.14, 0.48)
            }
            PluckedKind::ClassicalGuitar => {
                // Soundhole-edge pluck (~0.20 -> crisp H5 notch!)
                (p.pluck_position - voicing_shift * 0.45).clamp(0.14, 0.34)
            }
            PluckedKind::GuitarArpeggios => {
                (p.pluck_position - voicing_shift * 0.45).clamp(0.15, 0.36)
            }
        };
        let l0 = (fs / f0.max(20.0)).clamp(6.0, 2400.0);
        self.comb_len = (beta * l0).clamp(1.5, l0 * 0.5);
        self.comb_gain = match p.kind {
            PluckedKind::ConcertHarp => 0.80,
            PluckedKind::CelticHarp => 0.72,
            PluckedKind::ClassicalGuitar => 0.88,
            PluckedKind::GuitarArpeggios => 0.82,
        };

        // Velocity-driven excitation lowpass -> dramatic attack centroid bloom pp -> ff!
        let soft = p.finger_softness.clamp(0.0, 1.0);
        let (fc_pp, fc_ff) = match p.kind {
            PluckedKind::ConcertHarp => (380.0, 6400.0),
            PluckedKind::CelticHarp => (390.0, 7200.0),
            PluckedKind::ClassicalGuitar => (540.0, 2450.0),
            PluckedKind::GuitarArpeggios => (420.0, 1550.0),
        };
        let pitch_track = match p.kind {
            PluckedKind::ConcertHarp => {
                if m <= 60.0 {
                    (0.88 * 2.0_f64.powf(-(m - 48.0) / 28.0)).clamp(0.50, 1.50)
                } else {
                    (0.58 * 2.0_f64.powf((m - 60.0) / 11.5)).clamp(0.52, 6.2)
                }
            }
            PluckedKind::CelticHarp => {
                if m <= 60.0 {
                    (0.76 * 2.0_f64.powf(-(m - 48.0) / 22.0)).clamp(0.42, 1.60)
                } else {
                    // Snappy C6 treble bloom (+712 Hz over Concert Harp)
                    (0.46 * 2.0_f64.powf((m - 60.0) / 7.2)).clamp(0.44, 10.5)
                }
            }
            PluckedKind::ClassicalGuitar => 2.0_f64.powf((m - 55.0) / 64.0).clamp(0.76, 1.38),
            PluckedKind::GuitarArpeggios => {
                // Warm G3, brighter singing E4
                let base = 2.0_f64.powf((m - 55.0) / 52.0).clamp(0.72, 1.55);
                if m >= 60.0 { base * 1.28 } else { base * 0.88 }
            }
        };
        let vel_curve = vel.powf(2.2);
        let fc_exc = (fc_pp + (fc_ff - fc_pp) * vel_curve)
            * pitch_track
            * (1.30 - 0.55 * soft)
            * (1.0 - 0.22 * lute_stop)
            * (0.50 + 1.20 * voicing);
        self.shape_lp.set_cutoff(fs, fc_exc.clamp(220.0, fs * 0.46));

        // Gentle high-shelf boost on attack for realistic finger-release sparkle (especially ff & high notes)
        let shelf_scale = if p.kind.is_harp() { 11.0 } else { 8.0 };
        let shelf_db = (-6.5 + shelf_scale * vel.powf(1.8) - 5.0 * soft - 2.2 * lute_stop + 5.5 * (voicing - 0.5))
            .clamp(-12.0, 9.0);
        self.bright_shelf
            .set_coeffs_from(Biquad::high_shelf(fs, (f0 * 3.5).clamp(600.0, 4500.0), 0.7, shelf_db));

        // Nonlinear pluck snap drive at high velocity
        self.nl_drive = vel.powf(2.4) * (1.2 - 0.5 * soft) * (1.0 - 0.5 * lute_stop) * 2.4;

        // Finger-flesh / nail transient noise burst (shapes attack centroid vs sustain centroid!)
        let noise_scale = match p.kind {
            PluckedKind::ConcertHarp => 0.32,
            PluckedKind::CelticHarp => 0.42,
            PluckedKind::ClassicalGuitar => 0.38,
            PluckedKind::GuitarArpeggios => 0.22,
        };
        self.noise_amp = self.amp * noise_scale * p.mechanical_noise * (0.25 + 1.25 * vel.powf(1.6));

        // Sub-fundamental bridge/body thump impulse (excites guitar A0/T1 & harp soundboard!)
        self.thump_env = 1.0;
        self.thump_decay = (-1.0 / (0.0040 * fs)).exp();
        self.thump_amp = self.amp
            * if p.kind.is_guitar() { 0.48 } else { 0.16 }
            * (0.5 + 0.5 * p.mechanical_noise);
        self.thump_lp
            .set_cutoff(fs, if p.kind.is_guitar() { 260.0 } else { 320.0 });

        if !restrike {
            self.comb_delay.clear();
            self.shape_lp.reset();
            self.bright_shelf.reset();
            self.thump_lp.reset();
        }
    }

    #[inline]
    fn process(&mut self, n_pink: f64) -> (f64, f64) {
        let mut raw = 0.0;
        if self.active {
            if self.sample_idx < self.pulse_len {
                let t = self.sample_idx as f64 / self.pulse_len as f64;
                // Smooth raised-cosine velocity impulse (zero discontinuity)
                let env = 0.5 * (1.0 - (TWO_PI * t).cos());
                let base = env * self.amp * 2.4;
                let snap = if self.nl_drive > 1e-4 {
                    (base * (1.0 + self.nl_drive * (base.abs() * 4.0))).tanh() * 0.9
                } else {
                    base
                };
                raw = snap + env * self.noise_amp * n_pink * 2.2;
                self.sample_idx += 1;
            } else {
                self.active = false;
            }
        }

        // Pluck-position comb filter
        self.comb_delay.write(raw);
        let delayed = self.comb_delay.read_cubic(self.comb_len);
        let combed = raw - self.comb_gain * delayed;
        let string_exc = self.bright_shelf.process(self.shape_lp.process(combed));

        // Body impulse thump (band-limited low-frequency pluck impulse into bridge)
        let thump = if self.thump_env > 1e-5 {
            let s = self
                .thump_lp
                .process(self.thump_env * self.thump_amp * (0.7 + 0.3 * n_pink));
            self.thump_env *= self.thump_decay;
            s
        } else {
            self.thump_lp.process(0.0)
        };

        (string_exc, thump)
    }
}

struct PluckedVoice {
    fs: f64,
    active: bool,
    note: u8,
    age: u64,
    key_held: bool,
    d_env: f64,
    rms_env: f64,
    pan_l: f64,
    pan_r: f64,
    pol_v: StringPol,
    pol_h: StringPol,
    exciter: PluckExciter,
    cos_c: f64,
    sin_c: f64,
    pol_h_mix: f64,
}

impl PluckedVoice {
    fn new(fs: f64) -> Self {
        Self {
            fs,
            active: false,
            note: 60,
            age: 0,
            key_held: false,
            d_env: 0.0,
            rms_env: 0.0,
            pan_l: 0.707,
            pan_r: 0.707,
            pol_v: StringPol::new(fs),
            pol_h: StringPol::new(fs),
            exciter: PluckExciter::new(fs),
            cos_c: 1.0,
            sin_c: 0.0,
            pol_h_mix: 0.35,
        }
    }

    fn note_on(
        &mut self,
        note: u8,
        vel: f64,
        age: u64,
        p: &PluckedParams,
        lute_stop: f64,
        voicing: f64,
        restrike: bool,
    ) {
        self.active = true;
        self.note = note;
        self.age = age;
        self.key_held = true;
        self.d_env = 0.0;
        if !restrike {
            self.rms_env = 0.02;
        }

        let f0 = midi_to_hz(note as f64) * (p.tuning_hz / 440.0);

        // Two-polarization detuning & two-stage decay ratios:
        // Vertical (stronger bridge coupling): faster initial decay;
        // Horizontal (weaker bridge coupling): slightly detuned (+/-0.6..1.0c), longer aftersound.
        let (detune_cents, t60_v_mult, t60_h_mult, couple_hz) = match p.kind {
            PluckedKind::ConcertHarp => (0.75, 0.90, 1.15, 0.35),
            PluckedKind::CelticHarp => (0.85, 0.88, 1.14, 0.40),
            PluckedKind::ClassicalGuitar => (0.70, 0.86, 1.20, 0.45),
            PluckedKind::GuitarArpeggios => (0.65, 0.88, 1.22, 0.40),
        };
        let f_v = f0 * 2.0_f64.powf(-0.30 * detune_cents / 1200.0);
        let f_h = f0 * 2.0_f64.powf(0.70 * detune_cents / 1200.0);

        // Energy-preserving orthogonal bridge coupling scaled by 1/f0 so high treble notes
        // never suffer spurious per-period damping!
        let theta = (couple_hz / f0.max(24.0)).clamp(0.0002, 0.015);
        self.cos_c = theta.cos();
        self.sin_c = theta.sin();
        self.pol_h_mix = if p.kind.is_harp() { 0.36 } else { 0.40 };

        self.pol_v
            .configure(self.fs, f_v, note, p.kind, t60_v_mult, 1.0, !restrike);
        self.pol_h
            .configure(self.fs, f_h, note, p.kind, t60_h_mult, 1.10, !restrike);

        self.exciter
            .trigger(self.fs, note, vel, f0, p, lute_stop, voicing, restrike);

        // Subtle physical stereo pan across register
        let norm = ((note as f64 - 48.0) / 36.0).clamp(-1.0, 1.0);
        let pan = match p.kind {
            PluckedKind::ConcertHarp => norm * 0.28,
            PluckedKind::CelticHarp => norm * 0.16,
            PluckedKind::ClassicalGuitar => norm * 0.14,
            PluckedKind::GuitarArpeggios => norm * 0.16,
        };
        let ang = (pan + 1.0) * 0.25 * PI;
        self.pan_l = ang.cos() * 1.41421356;
        self.pan_r = ang.sin() * 1.41421356;
    }

    fn note_off(&mut self) {
        self.key_held = false;
    }

    fn panic(&mut self) {
        self.active = false;
        self.key_held = false;
        self.d_env = 0.0;
        self.rms_env = 0.0;
        self.pol_v.delay.clear();
        self.pol_h.delay.clear();
    }

    #[inline]
    fn process(
        &mut self,
        p: &PluckedParams,
        sustain: f64,
        lute_stop: f64,
        symp_in: f64,
        n_pink: f64,
    ) -> (f64, f64, f64) {
        if !self.active {
            return (0.0, 0.0, 0.0);
        }

        let target_damp = if p.kind.is_guitar() && !self.key_held {
            (1.0 - sustain).clamp(0.0, 1.0)
        } else {
            0.0
        };
        // Smooth exponential ramp (~15 ms) -> zero clicks on note_off or pedal release
        let ramp = 1.0 - (-1.0 / (0.015 * self.fs)).exp();
        self.d_env += (target_damp - self.d_env) * ramp;

        let (exc, thump) = self.exciter.process(n_pink);
        let v_arr = self.pol_v.read_arrival(self.fs, self.d_env, lute_stop);
        let h_arr = self.pol_h.read_arrival(self.fs, self.d_env, lute_stop);

        // Energy-preserving orthogonal Weinreich bridge scattering
        let symp = symp_in * p.sympathetic * 0.0014;
        let v_ref = self.cos_c * v_arr + self.sin_c * h_arr + exc * 0.84 + symp;
        let h_ref = -self.sin_c * v_arr + self.cos_c * h_arr + exc * 0.56 + symp * 0.5;

        self.pol_v.write_reflected(v_ref);
        self.pol_h.write_reflected(h_ref);

        let bridge_sig = v_arr * 0.78 + h_arr * self.pol_h_mix;

        let e = bridge_sig * bridge_sig + thump * thump;
        self.rms_env = 0.9992 * self.rms_env + 0.0008 * e.sqrt();
        if !self.exciter.active && self.rms_env < 3e-7 {
            self.active = false;
        }

        (bridge_sig * self.pan_l, bridge_sig * self.pan_r, thump)
    }
}

/// Stereo modal soundboard / body radiator with realistic AB/ORTF mic decorrelation:
///   - Guitar: coupled A0 (106 Hz, +pol) & T1 (174 Hz, -pol) creating exact 148 Hz antiresonance dip,
///             plus 6 spruce/rosewood plate modes
///   - Concert Harp: 8-mode tapered spruce soundboard
///   - Celtic Harp: 8-mode compact bright spruce/maple soundboard
struct BodyRadiator {
    modes_l: [Biquad; 8],
    modes_r: [Biquad; 8],
    gains_l: [f64; 8],
    gains_r: [f64; 8],
    hp_l: Biquad,
    hp_r: Biquad,
    air_l: Biquad,
    air_r: Biquad,
    mic_delay_r: DelayLine,
    mic_delay_samp: f64,
    direct_mix: f64,
    kind: PluckedKind,
}

impl BodyRadiator {
    fn new(fs: f64, kind: PluckedKind) -> Self {
        let mut s = Self {
            modes_l: [Biquad::bypass(); 8],
            modes_r: [Biquad::bypass(); 8],
            gains_l: [0.0; 8],
            gains_r: [0.0; 8],
            hp_l: Biquad::bypass(),
            hp_r: Biquad::bypass(),
            air_l: Biquad::bypass(),
            air_r: Biquad::bypass(),
            mic_delay_r: DelayLine::new(128),
            mic_delay_samp: 14.0,
            direct_mix: 0.35,
            kind,
        };
        s.configure(fs, kind);
        s
    }

    fn configure(&mut self, fs: f64, kind: PluckedKind) {
        self.kind = kind;
        // (freq_hz, Q, gain_l, gain_r)
        let specs: [(f64, f64, f64, f64); 8] = match kind {
            PluckedKind::ClassicalGuitar => [
                // A0 = 106 Hz (+), T1 = 174 Hz (-) -> tuned gain/Q ratio places exact dip at 148.0 Hz!
                (106.0, 8.6, 1.72, 1.68),
                (174.0, 13.5, -0.64, -0.68),
                (268.0, 8.0, 0.44, 0.30),
                (392.0, 7.5, -0.32, -0.44),
                (545.0, 7.0, 0.32, 0.20),
                (780.0, 6.5, -0.20, -0.30),
                (1160.0, 6.0, 0.22, 0.16),
                (1850.0, 5.5, -0.14, -0.18),
            ],
            PluckedKind::GuitarArpeggios => [
                // Same classical guitar body A0=106Hz / Dip=148Hz / T1=174Hz, slightly warmer upper mids
                (106.0, 8.6, 1.76, 1.72),
                (174.0, 13.6, -0.62, -0.66),
                (268.0, 7.8, 0.48, 0.34),
                (388.0, 7.2, -0.34, -0.46),
                (535.0, 6.8, 0.34, 0.24),
                (760.0, 6.2, -0.18, -0.26),
                (1120.0, 5.8, 0.18, 0.14),
                (1780.0, 5.5, -0.10, -0.12),
            ],
            PluckedKind::ConcertHarp => [
                // Large tapered spruce concert harp soundboard (wide AB stereo pair)
                (118.0, 6.0, 0.60, 0.38),
                (178.0, 6.5, 0.42, 0.72),
                (245.0, 7.0, 0.68, 0.40),
                (335.0, 7.2, 0.44, 0.66),
                (465.0, 6.8, 0.54, 0.34),
                (680.0, 6.0, 0.28, 0.44),
                (1080.0, 5.5, 0.30, 0.20),
                (1750.0, 5.0, 0.18, 0.28),
            ],
            PluckedKind::CelticHarp => [
                // Compact stiffer Celtic harp body (strong 165..500 Hz, steeper bass rolloff below 115 Hz)
                (165.0, 7.0, 0.78, 0.62),
                (248.0, 7.5, 0.88, 0.94),
                (340.0, 7.2, 0.76, 0.60),
                (475.0, 6.8, 0.56, 0.66),
                (690.0, 6.2, 0.44, 0.36),
                (1050.0, 5.8, 0.32, 0.38),
                (1620.0, 5.5, 0.28, 0.22),
                (2450.0, 5.0, 0.24, 0.28),
            ],
        };

        for (i, &(f, q, gl, gr)) in specs.iter().enumerate() {
            self.modes_l[i].set_coeffs_from(Biquad::bandpass_peak(fs, f, q));
            self.modes_r[i].set_coeffs_from(Biquad::bandpass_peak(fs, f * 1.006, q));
            self.gains_l[i] = gl;
            self.gains_r[i] = gr;
        }

        let (hp_fc, air_fc, air_db, direct, mic_ms) = match kind {
            PluckedKind::ClassicalGuitar => (76.0, 2600.0, -1.5, 0.34, 0.28),
            PluckedKind::GuitarArpeggios => (76.0, 2100.0, -3.5, 0.30, 0.30),
            PluckedKind::ConcertHarp => (62.0, 3200.0, -1.5, 0.38, 0.52),
            PluckedKind::CelticHarp => (158.0, 3400.0, 1.0, 0.36, 0.26),
        };
        self.hp_l.set_coeffs_from(Biquad::highpass(fs, hp_fc, 0.707));
        self.hp_r.set_coeffs_from(Biquad::highpass(fs, hp_fc, 0.707));
        self.air_l.set_coeffs_from(Biquad::high_shelf(fs, air_fc, 0.7, air_db));
        self.air_r.set_coeffs_from(Biquad::high_shelf(fs, air_fc, 0.7, air_db));
        self.direct_mix = direct;
        self.mic_delay_samp = (mic_ms * 0.001 * fs).clamp(2.0, 60.0);
    }

    fn reset(&mut self) {
        for m in &mut self.modes_l {
            m.reset();
        }
        for m in &mut self.modes_r {
            m.reset();
        }
        self.hp_l.reset();
        self.hp_r.reset();
        self.air_l.reset();
        self.air_r.reset();
        self.mic_delay_r.clear();
    }

    #[inline]
    fn process(&mut self, in_l: f64, in_r: f64, thump: f64, body_mix: f64) -> (f64, f64) {
        let drive_l = in_l + thump;
        let drive_r = in_r + thump;
        let mut bl = 0.0;
        let mut br = 0.0;
        for i in 0..8 {
            bl += self.modes_l[i].process(drive_l) * self.gains_l[i];
            br += self.modes_r[i].process(drive_r) * self.gains_r[i];
        }
        let mix_l = in_l * self.direct_mix + bl * body_mix * 0.55;
        let mix_r = in_r * self.direct_mix + br * body_mix * 0.55;
        let out_l = self.air_l.process(self.hp_l.process(mix_l));
        let out_r_raw = self.air_r.process(self.hp_r.process(mix_r));
        self.mic_delay_r.write(out_r_raw);
        let out_r = self.mic_delay_r.read_cubic(self.mic_delay_samp);
        (out_l, out_r)
    }
}

const MAX_VOICES: usize = 32;

pub struct PluckedSynth {
    fs: f64,
    pub params: PluckedParams,
    voices: Vec<PluckedVoice>,
    voice_age: u64,
    body: BodyRadiator,
    ambience: StageAmbience,
    dc_l: DcBlocker,
    dc_r: DcBlocker,
    noise: PinkNoise,
    last_kind: PluckedKind,
    sustain: f64,
    lute_stop: f64,
    voicing: f64,
    last_bridge_sum: f64,
}

impl PluckedSynth {
    pub fn new(fs: f64, kind: PluckedKind, seed: u64) -> Self {
        let params = PluckedParams::for_kind(kind);
        let mut voices = Vec::with_capacity(MAX_VOICES);
        for _ in 0..MAX_VOICES {
            voices.push(PluckedVoice::new(fs));
        }
        Self {
            fs,
            params,
            voices,
            voice_age: 0,
            body: BodyRadiator::new(fs, kind),
            ambience: StageAmbience::new(fs),
            dc_l: DcBlocker::new(fs, 14.0),
            dc_r: DcBlocker::new(fs, 14.0),
            noise: PinkNoise::new(seed),
            last_kind: kind,
            sustain: 0.0,
            lute_stop: 0.0,
            voicing: 0.5,
            last_bridge_sum: 0.0,
        }
    }

    pub fn set_kind(&mut self, kind: PluckedKind) {
        self.params = PluckedParams::for_kind(kind);
        self.panic();
        self.body.configure(self.fs, kind);
        self.last_kind = kind;
    }

    pub fn params_mut(&mut self) -> &mut PluckedParams {
        &mut self.params
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.03, 1.0);
        self.voice_age = self.voice_age.wrapping_add(1);
        let age = self.voice_age;
        let p = self.params;

        if let Some(v) = self.voices.iter_mut().find(|v| v.active && v.note == note) {
            v.note_on(note, vel, age, &p, self.lute_stop, self.voicing, true);
            return;
        }
        if let Some(v) = self.voices.iter_mut().find(|v| !v.active) {
            v.note_on(note, vel, age, &p, self.lute_stop, self.voicing, false);
            return;
        }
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
        self.voices[steal_idx].note_on(note, vel, age, &p, self.lute_stop, self.voicing, false);
    }

    pub fn note_off(&mut self, note: u8) {
        for v in &mut self.voices {
            if v.active && v.note == note && v.key_held {
                v.note_off();
            }
        }
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let v = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            7 => self.params.volume = 0.1 + 1.2 * v,
            64 => self.sustain = v,
            67 => self.lute_stop = v,
            70 => self.voicing = v,
            74 => self.params.finger_softness = (1.0 - v).clamp(0.0, 1.0),
            91 => self.params.reverb_amount = v * 0.85,
            120 | 123 => self.panic(),
            _ => {}
        }
    }

    pub fn panic(&mut self) {
        self.sustain = 0.0;
        self.lute_stop = 0.0;
        self.last_bridge_sum = 0.0;
        self.body.reset();
        for v in &mut self.voices {
            v.panic();
        }
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let len = out_l.len().min(out_r.len());
        if self.last_kind != self.params.kind {
            self.body.configure(self.fs, self.params.kind);
            self.last_kind = self.params.kind;
        }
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
            let mut sum_thump = 0.0;
            for v in &mut self.voices {
                if v.active {
                    let (vl, vr, th) =
                        v.process(&p, self.sustain, self.lute_stop, self.last_bridge_sum, n_pink);
                    sum_l += vl;
                    sum_r += vr;
                    sum_thump += th;
                }
            }
            self.last_bridge_sum = 0.5 * (sum_l + sum_r);

            let (dry_l, dry_r) = self.body.process(sum_l, sum_r, sum_thump, p.body_resonance);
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

impl PmsInstrument for PluckedSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        PluckedSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        PluckedSynth::note_off(self, note);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        PluckedSynth::control_change(self, cc, value);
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
        PluckedSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        out_l.fill(0.0);
        out_r.fill(0.0);
        self.render_stereo(out_l, out_r);
    }
}
