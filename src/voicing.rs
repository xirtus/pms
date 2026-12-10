//! Last stage of every instrument: body voicing and the player's unsteadiness.
//!
//! *Voicing* is the instrument's average radiation, corrected region by region against the
//! reference study (`tools/bench/voice.py`): thirteen resonant regions from 63 Hz to 15 kHz, each
//! a constant-Q band in series. *Life* is what a held note never loses on a real instrument: lip,
//! throat, reed and bow contact drift by tiny amounts, so each region of the spectrum breathes
//! on its own, a few times a second, by a fraction of a decibel to a few. Both are measured
//! numbers per instrument (`voicing_tables.rs`), deterministic per seed.
use crate::instrument::{ControlSpec, PmsInstrument};
use crate::wear::Wear;

#[path = "voicing_tables.rs"]
mod tables;

pub const REGIONS: usize = 13;
const HZ: [f64; REGIONS] = [63.0, 100.0, 158.0, 250.0, 397.0, 632.0, 1000.0, 1581.0, 2510.0, 3969.0, 6325.0, 10_000.0, 15_000.0];
const Q: f64 = 1.75;
const STEP: usize = 32;

/// Region gains in dB, unsteadiness in dB (below 500 Hz, 0.5-2 kHz, above) and its rate in Hz.
pub struct Voicing {
    pub id: &'static str,
    pub gain: [f32; REGIONS],
    pub life: [f32; 3],
    /// What each fingering, string or slide position adds: (MIDI note, region gains dB), interpolated between.
    pub notes: &'static [(u8, [f32; REGIONS])],
    /// What playing as softly / as loudly as possible adds, re the expression `mid` (MIDI 0..127).
    pub soft: [f32; REGIONS],
    pub loud: [f32; REGIONS],
    pub mid: f32,
}

impl Voicing {
    fn at(&self, note: f64, expr: f64, k: usize) -> f64 {
        let mut g = self.gain[k] as f64;
        if let (Some(a), Some(b)) = (self.notes.first(), self.notes.last()) {
            let n = note.clamp(a.0 as f64, b.0 as f64);
            let j = self.notes.iter().position(|x| x.0 as f64 >= n).unwrap_or(0);
            let (hi, lo) = (&self.notes[j], &self.notes[j.saturating_sub(1)]);
            let x = if hi.0 > lo.0 { (n - lo.0 as f64) / (hi.0 - lo.0) as f64 } else { 1.0 };
            g += lo.1[k] as f64 * (1.0 - x) + hi.1[k] as f64 * x;
        }
        let mid = self.mid as f64;
        let d = if expr < mid { (mid - expr) / (mid - 30.0).max(10.0) } else { (expr - mid) / (127.0 - mid).max(10.0) };
        (g + d.min(1.2) * if expr < mid { self.soft[k] } else { self.loud[k] } as f64).clamp(-15.0, 15.0)
    }
}

pub fn table(id: &str) -> Option<&'static Voicing> {
    // instruments without a reference of their own borrow their nearest relative's
    let id = match id {
        "eb_clarinet" => "bb_clarinet",
        "musicman" => "j_bass",
        other => other,
    };
    tables::VOICINGS.iter().find(|v| v.id == id)
}

#[derive(Clone, Copy, Default)]
struct Region {
    b: f64,
    a1: f64,
    a2: f64,
    z: [[f64; 2]; 2],
    db: f64,
    goal: f64,
    life: f64,
    /// Two-stage smoothed noise: the drift of this region.
    w: [f64; 2],
    c: f64,
    dc: f64,
}

impl Region {
    fn new(hz: f64, fs: f64) -> Self {
        let w = std::f64::consts::TAU * hz / fs;
        let al = w.sin() / (2.0 * Q);
        Self { b: al / (1.0 + al), a1: -2.0 * w.cos() / (1.0 + al), a2: (1.0 - al) / (1.0 + al), ..Self::default() }
    }
    /// Level at frequency f of `1 + (g - 1) band(f)`, dB.
    fn response(&self, f: f64, fs: f64, db: f64) -> f64 {
        let w = std::f64::consts::TAU * f / fs;
        let (c1, s1, c2, s2) = (w.cos(), -w.sin(), (2.0 * w).cos(), -(2.0 * w).sin());
        let (nr, ni) = (self.b * (1.0 - c2), -self.b * s2);
        let (dr, di) = (1.0 + self.a1 * c1 + self.a2 * c2, self.a1 * s1 + self.a2 * s2);
        let m = dr * dr + di * di;
        let (hr, hi) = ((nr * dr + ni * di) / m, (ni * dr - nr * di) / m);
        let k = 10f64.powf(db / 20.0) - 1.0;
        10.0 * ((1.0 + k * hr).powi(2) + (k * hi).powi(2)).max(1e-12).log10()
    }
}

/// Any engine, heard through its voicing.
pub struct Voiced {
    v: &'static Voicing,
    /// Section gains per dB of wanted curve (the regions overlap).
    solve: [[f64; REGIONS]; REGIONS],
    note: f64,
    expr: f64,
    inner: Box<dyn PmsInstrument>,
    r: Vec<Region>,
    rng: u64,
    pole: f64,
    norm: f64,
    /// Samples until the drift takes its next step, whatever block size the host uses.
    left: usize,
}

impl Voiced {
    pub fn wrap(inner: Box<dyn PmsInstrument>, v: &'static Voicing, fs: f64, seed: u64) -> Self {
        let mut r: Vec<Region> = HZ.iter().filter(|&&h| h < 0.4 * fs).map(|&h| Region::new(h, fs)).collect();
        // invert the overlap matrix (measured at 3 dB) by Gauss-Jordan; it is strongly diagonal
        let n = r.len();
        let mut m = [[0.0; REGIONS]; REGIONS];
        let mut inv = [[0.0; REGIONS]; REGIONS];
        for k in 0..n {
            inv[k][k] = 1.0;
            for j in 0..n {
                m[k][j] = r[j].response(HZ[k], fs, 3.0) / 3.0;
            }
        }
        for k in 0..n {
            let d = m[k][k];
            for j in 0..n {
                m[k][j] /= d;
                inv[k][j] /= d;
            }
            for i in (0..n).filter(|&i| i != k) {
                let f = m[i][k];
                for j in 0..n {
                    m[i][j] -= f * m[k][j];
                    inv[i][j] -= f * inv[k][j];
                }
            }
        }
        for (k, s) in r.iter_mut().enumerate() {
            s.life = v.life[if HZ[k] < 500.0 { 0 } else if HZ[k] < 2000.0 { 1 } else { 2 }] as f64;
        }
        // drift with a corner near 7 Hz, unit variance after two poles
        let expr = inner.get_control("expression").map_or(v.mid as f64, |x| 127.0 * x);
        let p = (-std::f64::consts::TAU * 7.0 * STEP as f64 / fs).exp();
        let norm = ((1.0 - p * p).powi(3) / (1.0 + p * p)).sqrt() / (1.0 - p).powi(2);
        let mut s = Self { v, solve: inv, note: 60.0, expr, inner, r, rng: seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1, pole: p, norm, left: 0 };
        s.aim();
        for x in &mut s.r {
            x.db = x.goal;
            x.c = 10f64.powf(x.db / 20.0) - 1.0;
        }
        s
    }

    /// Section gains for the current note and dynamic.
    fn aim(&mut self) {
        let n = self.r.len();
        let want: [f64; REGIONS] = std::array::from_fn(|k| if k < n { self.v.at(self.note, self.expr, k) } else { 0.0 });
        for (s, row) in self.r.iter_mut().zip(&self.solve) {
            s.goal = row.iter().zip(&want).map(|(a, b)| a * b).sum::<f64>().clamp(-20.0, 20.0);
        }
    }

    fn drift(&mut self) {
        let (p, q) = (self.pole, 1.0 - self.pole);
        for s in &mut self.r {
            // a new fingering settles in about 12 ms
            s.db += (s.goal - s.db) * 0.055;
            if s.life > 0.0 {
                let mut z = self.rng;
                z ^= z << 13;
                z ^= z >> 7;
                z ^= z << 17;
                self.rng = z;
                let x = ((z >> 11) as f64 / (1u64 << 53) as f64 - 0.5) * 12f64.sqrt();
                s.w[0] = p * s.w[0] + q * x;
                s.w[1] = p * s.w[1] + q * s.w[0];
            }
            let to = 10f64.powf((s.db + s.life * (s.w[1] * self.norm).clamp(-3.0, 3.0)) / 20.0) - 1.0;
            s.dc = (to - s.c) / STEP as f64;
        }
    }
}

impl PmsInstrument for Voiced {
    fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity > 0 {
            self.note = note as f64;
            self.aim();
        }
        self.inner.note_on(note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        self.inner.note_off(note);
    }
    fn note_off_velocity(&mut self, note: u8, velocity: u8) {
        self.inner.note_off_velocity(note, velocity);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        self.inner.control_change(cc, value);
        if cc == 11 {
            self.expr = value as f64;
            self.aim();
        }
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        self.inner.pitch_bend(value_14bit);
    }
    fn set_bend_range(&mut self, semitones: f64) {
        self.inner.set_bend_range(semitones);
    }
    fn channel_pressure(&mut self, v: f64) {
        self.inner.channel_pressure(v);
    }
    fn poly_pressure(&mut self, note: u8, v: f64) {
        self.inner.poly_pressure(note, v);
    }
    fn note_bend(&mut self, note: u8, semitones: f64) {
        self.inner.note_bend(note, semitones);
    }
    fn note_timbre(&mut self, note: u8, v: f64) {
        self.inner.note_timbre(note, v);
    }
    fn controls(&self) -> &'static [ControlSpec] {
        self.inner.controls()
    }
    fn set_control(&mut self, id: &str, norm: f64) -> bool {
        if id == "expression" {
            self.expr = 127.0 * norm;
            self.aim();
        }
        self.inner.set_control(id, norm)
    }
    fn get_control(&self, id: &str) -> Option<f64> {
        self.inner.get_control(id)
    }
    fn set_wear(&mut self, wear: Wear) {
        self.inner.set_wear(wear);
    }
    fn wear(&self) -> Wear {
        self.inner.wear()
    }
    fn set_tuning_hz(&mut self, a4: f64) {
        self.inner.set_tuning_hz(a4);
    }
    fn set_micro_tuning(&mut self, cents: [f64; 12]) {
        self.inner.set_micro_tuning(cents);
    }
    fn panic(&mut self) {
        self.inner.panic();
        for s in &mut self.r {
            s.z = [[0.0; 2]; 2];
        }
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        self.inner.render(out_l, out_r);
        let len = out_l.len().min(out_r.len());
        let mut at = 0;
        while at < len {
            if self.left == 0 {
                self.drift();
                self.left = STEP;
            }
            let n = (len - at).min(self.left);
            self.left -= n;
            for s in &mut self.r {
                let (b, a1, a2, dc) = (s.b, s.a1, s.a2, s.dc);
                for (ch, out) in [&mut *out_l, &mut *out_r].into_iter().enumerate() {
                    let ([mut z0, mut z1], mut c) = (s.z[ch], s.c);
                    for y in &mut out[at..at + n] {
                        let x = *y as f64;
                        let v = b * x + z0;
                        z0 = z1 - a1 * v;
                        z1 = -b * x - a2 * v;
                        c += dc;
                        *y = (x + c * v) as f32;
                    }
                    s.z[ch] = [z0 + 1e-24, z1];
                }
                s.c += dc * n as f64;
            }
            at += n;
        }
        for y in out_l.iter_mut().chain(out_r.iter_mut()) {
            let a = y.abs();
            if a > 0.85 {
                *y = y.signum() * (0.85 + 0.14 * ((a - 0.85) / 0.14).tanh());
            }
        }
    }
}
