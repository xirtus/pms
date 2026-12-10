//! Instrument body and room-facing radiation as a bank of modes, plus the
//! sympathetic open strings that the bridge keeps ringing.
//!
//! Every mode is a damped resonance (frequency, Q) that radiates with its own
//! complex strength toward the mid and side of the microphone pair, so the two
//! channels differ per harmonic the way a directional radiator does. The mode
//! tables (`body_modes.rs`) are identified from the bridge-force-to-sound
//! transfer of the reference instruments.

use crate::bowed_string::InstrumentKind;
use crate::dsp::{midi_to_hz, Biquad, DelayLine, OnePole, TWO_PI};

pub const MAX_MODES: usize = 64;

/// One body mode in continuous-time form: impulse response
/// `exp(-pi f t / q) * (a cos(wd t) + c sin(wd t))` for mid (`m`) and side (`s`).
#[derive(Clone, Copy)]
pub struct Mode {
    pub f: f32,
    pub q: f32,
    pub m: [f32; 2],
    pub s: [f32; 2],
}

pub struct BodyTable {
    pub modes: &'static [Mode],
    /// Direct (massless) path gains for mid and side.
    pub direct: [f32; 2],
}

include!("body_modes.rs");

pub fn body_table(kind: InstrumentKind, section: bool) -> &'static BodyTable {
    match (kind, section) {
        (InstrumentKind::Violin, false) => &SOLO_VIOLIN,
        (InstrumentKind::Viola, false) => &SOLO_VIOLA,
        (InstrumentKind::Cello, false) => &SOLO_CELLO,
        (InstrumentKind::Bass, false) => &SOLO_BASS,
        (InstrumentKind::Violin, true) => &SEC_VIOLIN,
        (InstrumentKind::Viola, true) => &SEC_VIOLA,
        (InstrumentKind::Cello, true) => &SEC_CELLO,
        (InstrumentKind::Bass, true) => &SEC_BASS,
    }
}

/// Changes to the wooden box itself (wear): all neutral by default.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BodyWear {
    /// Open seams and a wandering sound post: modes drift and lose Q, 0..1.
    pub seams: f64,
    /// Something loose (seam, fingerboard, fine tuner) buzzes against the plate, 0..1.
    pub buzz: f64,
    pub seed: u64,
}

impl Default for BodyWear {
    fn default() -> Self {
        Self { seams: 0.0, buzz: 0.0, seed: 1 }
    }
}

pub struct ViolinBody {
    fs: f64,
    kind: InstrumentKind,
    table: &'static BodyTable,
    size: f64,
    n: usize,
    a1: [f64; MAX_MODES],
    a2: [f64; MAX_MODES],
    cm: [[f64; 2]; MAX_MODES],
    cs: [[f64; 2]; MAX_MODES],
    w1: [f64; MAX_MODES],
    w2: [f64; MAX_MODES],
    direct: [f64; 2],
    // Bridge mute and low-mid fullness
    mute_shelf: [Biquad; 2],
    mute_peak: [Biquad; 2],
    full: [Biquad; 2],
    mute_gain: f64,
    last: (f64, f64),
    buzz: f64,
    buzz_lp: OnePole,
    buzz_state: f64,
}

impl ViolinBody {
    pub fn new(fs: f64, kind: InstrumentKind, body_size_scale: f64) -> Self {
        Self::with_table(fs, kind, body_table(kind, false), body_size_scale)
    }

    pub fn with_table(fs: f64, kind: InstrumentKind, table: &'static BodyTable, body_size_scale: f64) -> Self {
        let mut buzz_lp = OnePole::new();
        buzz_lp.set_cutoff(fs, 2500.0);
        let mut b = Self {
            fs,
            kind,
            table,
            size: body_size_scale,
            n: table.modes.len().min(MAX_MODES),
            a1: [0.0; MAX_MODES],
            a2: [0.0; MAX_MODES],
            cm: [[0.0; 2]; MAX_MODES],
            cs: [[0.0; 2]; MAX_MODES],
            w1: [0.0; MAX_MODES],
            w2: [0.0; MAX_MODES],
            direct: [table.direct[0] as f64, table.direct[1] as f64],
            mute_shelf: [Biquad::bypass(); 2],
            mute_peak: [Biquad::bypass(); 2],
            full: [Biquad::bypass(); 2],
            mute_gain: 1.0,
            last: (-1.0, -1.0),
            buzz: 0.0,
            buzz_lp,
            buzz_state: 0.0,
        };
        b.set_wear(BodyWear::default());
        b.update_controls(0.5, 0.5, 0.0);
        b
    }

    /// (Re)build the mode filters. A smaller `size` raises every mode.
    pub fn set_wear(&mut self, w: BodyWear) {
        let t = 1.0 / self.fs;
        let mut z = w.seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1;
        let mut rnd = || {
            z ^= z << 13;
            z ^= z >> 7;
            z ^= z << 17;
            (z >> 11) as f64 / (1u64 << 52) as f64 - 1.0
        };
        for (i, md) in self.table.modes.iter().take(self.n).enumerate() {
            let (dev_f, dev_q) = (rnd(), rnd());
            let f = (md.f as f64 / self.size * (1.0 + 0.06 * w.seams * dev_f)).clamp(20.0, 0.45 * self.fs);
            let q = (md.q as f64 * (1.0 - 0.6 * w.seams * dev_q.abs())).max(1.5);
            let alpha = std::f64::consts::PI * f / q;
            let wd = (TWO_PI * f).powi(2) - alpha * alpha;
            let wd = wd.max(1.0).sqrt();
            let r = (-alpha * t).exp();
            let (c, s) = ((wd * t).cos(), (wd * t).sin());
            self.a1[i] = -2.0 * r * c;
            self.a2[i] = r * r;
            for (dst, src) in [(&mut self.cm[i], md.m), (&mut self.cs[i], md.s)] {
                // tables are scaled for 48 kHz
                let k = 48_000.0 * t;
                let (a, cc) = (src[0] as f64 * k, src[1] as f64 * k);
                dst[0] = a;
                dst[1] = r * (-a * c + cc * s);
            }
        }
        self.buzz = w.buzz;
    }

    /// `brightness` is kept for API compatibility (the string owns it now).
    pub fn update_controls(&mut self, _brightness: f64, fullness: f64, sordino: f64) {
        if (fullness - self.last.0).abs() < 1e-5 && (sordino - self.last.1).abs() < 1e-5 {
            return;
        }
        self.last = (fullness, sordino);
        let sc = self.kind.body_scale();
        let s = sordino.clamp(0.0, 1.0);
        // A mute is mass on the bridge: the bridge hill drops in frequency and
        // everything above it is shielded from the body.
        let shelf = Biquad::high_shelf(self.fs, (1700.0 * sc.powf(0.6)).clamp(500.0, 2500.0) * (1.0 - 0.3 * s), 0.8, -15.0 * s);
        let peak = Biquad::peaking(self.fs, (1050.0 * sc.powf(0.6)).clamp(300.0, 1400.0) * (1.0 - 0.2 * s), 1.4, 5.0 * s.sqrt() * s.min(0.5) * 2.0);
        let full = Biquad::peaking(self.fs, (420.0 * sc).clamp(75.0, 500.0), 1.0, (fullness.clamp(0.0, 1.0) - 0.5) * 12.0);
        for ch in 0..2 {
            self.mute_shelf[ch].set_coeffs_from(shelf);
            self.mute_peak[ch].set_coeffs_from(peak);
            self.full[ch].set_coeffs_from(full);
        }
        self.mute_gain = 1.0 - 0.2 * s;
    }

    /// Bridge force in, (mid, side) sound pressure out.
    #[inline]
    pub fn process_ms(&mut self, x: f64) -> (f64, f64) {
        let (mut m, mut s) = (self.direct[0] * x, self.direct[1] * x);
        for i in 0..self.n {
            let w = x - self.a1[i] * self.w1[i] - self.a2[i] * self.w2[i];
            m += self.cm[i][0] * w + self.cm[i][1] * self.w1[i];
            s += self.cs[i][0] * w + self.cs[i][1] * self.w1[i];
            self.w2[i] = self.w1[i];
            self.w1[i] = w;
        }
        if self.buzz > 0.0 {
            // A loose part lifts off on one half of the plate motion and lands with a tick.
            let thr = 0.004 / (0.05 + self.buzz);
            let gap = (m - thr).max(0.0);
            let hit = self.buzz_lp.process(gap - self.buzz_state);
            self.buzz_state = gap;
            m += self.buzz * 2.5 * hit;
            s += self.buzz * 1.2 * hit;
        }
        let g = self.mute_gain;
        let m = self.full[0].process(self.mute_peak[0].process(self.mute_shelf[0].process(m * g)));
        let s = self.full[1].process(self.mute_peak[1].process(self.mute_shelf[1].process(s * g)));
        (m, s)
    }

    #[inline]
    pub fn process_stereo(&mut self, bridge_force: f64) -> (f64, f64) {
        let (m, s) = self.process_ms(bridge_force);
        (m + s, m - s)
    }

    pub fn reset(&mut self) {
        self.w1 = [0.0; MAX_MODES];
        self.w2 = [0.0; MAX_MODES];
        for ch in 0..2 {
            self.mute_shelf[ch].reset();
            self.mute_peak[ch].reset();
            self.full[ch].reset();
        }
        self.buzz_state = 0.0;
    }
}

/// The four open strings, driven through the bridge by whatever is being played.
pub struct SympatheticStrings {
    delays: [DelayLine; 4],
    lps: [OnePole; 4],
    d_samples: [f64; 4],
    gain: [f64; 4],
    /// Strings damped by the left hand or being bowed themselves (0 = free, 1 = damped).
    pub damp: [f64; 4],
}

impl SympatheticStrings {
    pub fn new(fs: f64, kind: InstrumentKind) -> Self {
        let open = kind.open_midi();
        let max_len = (fs / 26.0) as usize + 16;
        let mut s = Self {
            delays: std::array::from_fn(|_| DelayLine::new(max_len)),
            lps: [OnePole::new(); 4],
            d_samples: [0.0; 4],
            gain: [0.0; 4],
            damp: [0.0; 4],
        };
        s.tune(fs, open, [0.0; 4]);
        s
    }

    /// Retune (slipped pegs detune the sympathetic strings too).
    pub fn tune(&mut self, fs: f64, open_midi: [f64; 4], cents: [f64; 4]) {
        for i in 0..4 {
            let hz = midi_to_hz(open_midi[i] + cents[i] / 100.0);
            self.lps[i].set_cutoff(fs, (hz * 18.0).min(0.4 * fs));
            self.d_samples[i] = (fs / hz - self.lps[i].phase_delay(fs, hz)).max(2.0);
            // free decay of an open string: about 3 sqrt(f) dB per second
            self.gain[i] = 10f64.powf(-3.0 * hz.sqrt() / hz / 20.0);
        }
    }

    #[inline]
    pub fn process(&mut self, bridge_in: f64) -> f64 {
        let mut sum = 0.0;
        for i in 0..4 {
            let g = self.gain[i] * (1.0 - 0.5 * self.damp[i]);
            let y = self.lps[i].process(self.delays[i].read_cubic(self.d_samples[i])) * g;
            self.delays[i].write(y + bridge_in);
            sum += y;
        }
        sum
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
