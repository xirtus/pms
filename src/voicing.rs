//! Last stage of every instrument: how its body, its player and the air around it reach the microphone.
//!
//! - *Regions*: the average radiation, thirteen constant-Q bands that follow note and dynamic.
//! - *Harmonics*: every fingering radiates each single harmonic differently (tone holes, bell,
//!   body modes), which no smooth curve describes. Per measured note there is a level for each of
//!   the first harmonics, realised as a minimum-phase filter, so it adds no latency.
//! - *Onset*: how much faster or slower each part of the spectrum speaks than the engine does.
//! - *Release*: the same for the end of a note.
//! - *Air*: a short dispersive path. Straight from a bore or string all harmonics peak together,
//!   which the ear reads as a sawtooth; radiation from several openings and a room spread them.
//! - *Sway*: a player is never still, so the weak early reflections slide against the direct sound.
//!   Every harmonic meets them in its own phase and wavers by itself while the pitch stays put.
//!
//! All of it is measured per instrument (`tools/clone.py`, `voicing_tables.rs`) and deterministic per seed.
use crate::instrument::{ControlSpec, PmsInstrument};
use crate::non_note::{AcousticSpaceFloor, SpaceFloorProfile};
use crate::wear::Wear;
use std::f64::consts::{LN_10, PI, TAU};

#[path = "voicing_tables.rs"]
mod tables;
#[path = "note_trim.rs"]
mod note_trim;

pub const REGIONS: usize = 13;
/// Harmonics described one by one.
pub const HARMONICS: usize = 32;
const HZ: [f64; REGIONS] = [63.0, 100.0, 158.0, 250.0, 397.0, 632.0, 1000.0, 1581.0, 2510.0, 3969.0, 6325.0, 10_000.0, 15_000.0];
const Q: f64 = 1.75;
const STEP: usize = 32;
/// Onset knots, seconds after the note speaks.
const KNOTS: [f64; 5] = [0.0, 0.025, 0.055, 0.11, 0.22];

/// Release knots, seconds after the last key is let go.
const STOPS: [f64; 8] = [0.0, 0.015, 0.03, 0.05, 0.08, 0.12, 0.18, 0.26];

pub struct Voicing {
    pub id: &'static str,
    /// Region gains, dB.
    pub gain: [f32; REGIONS],
    /// What each fingering, string or slide position adds: (MIDI note, region gains dB), interpolated between.
    pub notes: &'static [(u8, [f32; REGIONS])],
    /// What playing as softly / as loudly as possible adds, re the expression `mid` (MIDI 0..127).
    pub soft: [f32; REGIONS],
    pub loud: [f32; REGIONS],
    pub mid: f32,
    /// Level of harmonics 1..32 at each measured note, dB, and what soft and loud playing add.
    pub harm: &'static [(u8, [f32; HARMONICS])],
    pub harm_soft: [f32; HARMONICS],
    pub harm_loud: [f32; HARMONICS],
    /// Onset gain, dB, at `KNOTS` (then nothing): below 700 Hz, 0.7-2.6 kHz, above.
    pub onset: [[f32; 4]; 3],
    /// How long the engine takes to speak after note-on, s: the onset gains wait for it.
    pub speaks: f32,
    /// Release gain, dB, at `STOPS`, back to nothing 0.1 s later: a tongue or a lifted bow ends the
    /// sound faster than the resonator alone would, and the room goes on by itself.
    pub stop: [f32; 8],
    /// Reflection level, excursion in ms, rate in Hz.
    pub sway: [f32; 3],
    /// Dispersion 0..0.6.
    pub air: f32,
    /// The room: level, decay at 1 kHz (s), decay below 250 Hz and above 4 kHz against that, tone of
    /// what is sent in (dB above 2.5 kHz), depth of the slow movement of its walls of sound (ms).
    pub room: [f32; 6],
    /// Control settings that match the reference (its room, its attack, its slurs).
    pub set: &'static [(&'static str, f32)],
}

fn between<const N: usize>(t: &[(u8, [f32; N])], note: f64, k: usize) -> f64 {
    let (Some(a), Some(b)) = (t.first(), t.last()) else { return 0.0 };
    let n = note.clamp(a.0 as f64, b.0 as f64);
    let j = t.iter().position(|x| x.0 as f64 >= n).unwrap_or(0);
    let (hi, lo) = (&t[j], &t[j.saturating_sub(1)]);
    let x = if hi.0 > lo.0 { (n - lo.0 as f64) / (hi.0 - lo.0) as f64 } else { 1.0 };
    // beyond the measured range the correction is a guess: let go of it over a few semitones
    let far = 1.0 / (1.0 + ((note - n).abs() / 4.0).powi(2));
    (lo.1[k] as f64 * (1.0 - x) + hi.1[k] as f64 * x) * far
}

// Residual radiation at the 13 existing band centers, in dB. Rounded,
// conservative corrections to repeated deviations across training notes.
// Keep these separate from generated per-note fits and avoid boosting low
// capture noise under the lowest playable fundamental.
fn radiation(id: &str) -> [f64; REGIONS] {
    match id {
        "harmonica" => [0.0, 0.0, -0.125, -0.375, 0.5, 0.0, 0.25, 0.0, -0.25, -0.5, -0.125, -0.125, -0.125],
        "celtic_harp" => [0.0, 0.25, -0.375, 0.5, 0.0, -0.625, 0.125, 0.25, -0.5, -0.125, 0.0, 0.0, 0.0],
        "violin_bass" => [1.625, 1.0, 0.0, 0.125, -0.125, -0.125, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        "upright" => [0.25, 2.375, 1.125, -1.0, -1.0, -0.625, -0.25, -0.125, 0.0, 0.0, 0.0, 0.0, 0.0],
        "fretless" => [1.625, 1.25, -0.125, -0.25, -0.125, -0.125, -0.125, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        "j_bass" => [0.125, 0.375, 0.0, 0.125, -0.25, -0.75, -0.75, -0.25, -0.125, 0.0, 0.0, 0.0, 0.0],
        "sec_viola" => [-0.125, -0.5, -1.75, 2.75, 1.625, -2.875, 0.0, -1.375, -0.5, -0.75, -0.25, -0.125, 0.0],
        "solo_cello" => [0.25, -0.375, 0.375, 0.0, 0.0, 0.25, -0.375, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        "p_bass" => [0.,0.,0.,0.,-0.5,-1.5,-1.,0.,1.,3.,1.,1.,0.],
        "imperial6" => [0.,0.,0.,-0.5,-1.,-2.,-2.,-2.,0.,2.5,2.5,2.,1.],
        "solo_bass" => [0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.5,2.,2.],
        "sec_bass" => [0.,0.,0.,0.,0.,0.,-0.5,-0.5,-1.,-2.,-1.,0.,0.],
        "concert_harp" | "guitar_arpeggios" => [0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.5,3.,4.],
        "classical_guitar" => [0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,1.,3.],
        "pipe_organ" => [0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,2.,3.],
        "marimba" => [0.,0.,0.,0.,0.,2.,3.,4.,3.,0.,0.,-3.,-4.],
        "vibraphone" => [0.,0.,0.,0.,0.,0.,0.,-1.,-3.,-4.,0.,2.,0.],
        "tubular_bells" => [0.,0.,0.,0.,-2.,-2.,0.,0.,2.,0.,0.,1.,0.],
        "bongos" => [0.,0.,0.,0.,0.,0.,-1.,-2.,-2.,-2.,-2.,-2.,-2.],
        "congas" => [0.,0.,0.,0.,0.,2.,1.,2.,2.,1.,1.,2.,2.],
        "harpsichord" => [0.,0.,0.,0.,0.,-1.,0.,0.,-1.,-1.,0.,3.,4.],
        "timpani" => [0.,0.,0.,2.,3.,3.,3.,4.,4.,4.,4.,3.,3.],
        "xylophone" => [0.,0.,0.,0.,0.,2.,-3.,-1.,0.,0.,-3.,-1.,0.],
        "kalimba" => [0.,0.,0.,0.,0.,0.,1.,3.,3.,0.,3.,4.,4.],
        _ => [0.; REGIONS],
    }
}

impl Voicing {
    fn dynamic(&self, expr: f64, soft: f32, loud: f32) -> f64 {
        let mid = self.mid as f64;
        if expr < mid {
            ((mid - expr) / (mid - 30.0).max(10.0)).min(1.2) * soft as f64
        } else {
            ((expr - mid) / (127.0 - mid).max(10.0)).min(1.2) * loud as f64
        }
    }
    fn region(&self, note: f64, expr: f64, k: usize) -> f64 {
        (self.gain[k] as f64 + between(self.notes, note, k) + self.dynamic(expr, self.soft[k], self.loud[k])).clamp(-15.0, 15.0)
    }
    fn harmonic(&self, note: f64, expr: f64, k: usize) -> f64 {
        let mut db = between(self.harm, note, k) + self.dynamic(expr, self.harm_soft[k], self.harm_loud[k]);
        if self.id == "flute" && k == 1 {
            // Gently ease the octave partial across the upper register.
            // Keep the lower harmonics present through changes of fingering.
            let upper = ((note - 72.0) / 6.0).clamp(0.0, 1.0)
                * ((90.0 - note) / 9.0).clamp(0.0, 1.0);
            db -= 2.6 * upper;
        }
        if self.id == "tenor_sax" {
            // A hard middle-register tongue overemphasized the ninth
            // partial and masked the fundamental. Taper out toward pp.
            let pressure = ((expr - 40.0) / 56.0).clamp(0.0, 1.0);
            let mid = (1.0 - (note - 58.0).abs() / 4.0).max(0.0);
            let body = (1.0 - (note - 60.0).abs() / 5.0).max(0.0);
            db += pressure * match k {
                0 => 1.05 * mid + 0.35 * body,
                1 => -0.75 * body,
                8..=12 => -2.45 * mid,
                _ => 0.0,
            };
            // Restore the bell's upper-register third and fourth partials.
            let high = ((note - 69.0) / 6.0).clamp(0.0, 1.0);
            db += high * match k { 1 => 0.9, 2 => 2.7, 3 => 3.0, _ => 0.0 };
        }
        db.clamp(-18.0, 15.0)
    }
}

#[path = "phrase_radiation.rs"]
mod phrase_radiation;
#[path = "body_radiation.rs"]
mod body_radiation;
#[path = "partial_balance.rs"]
mod partial_balance;

// Interpolate first in playing strength, then between adjacent fingerings.
// No allocation or trigonometry on a controller change.
fn interpolate<const N: usize>(rows: &[(u8, u8, [i8; N])], note: f64, strength: f64) -> [f64; N] {
    if rows.is_empty() { return [0.0; N]; }
    let at = rows.partition_point(|r| (r.0 as f64) < note);
    let lo = rows[at.saturating_sub(1)].0;
    let hi = rows[at.min(rows.len()-1)].0;
    let sample = |key| -> [f64; N] {
        let slice = &rows[rows.partition_point(|r| r.0 < key)..rows.partition_point(|r| r.0 <= key)];
        let k = slice.partition_point(|r| (r.1 as f64) < strength);
        let a = &slice[k.saturating_sub(1)];
        let b = &slice[k.min(slice.len()-1)];
        let t = if b.1 > a.1 { (strength - a.1 as f64) / (b.1-a.1) as f64 } else { 0.0 };
        std::array::from_fn(|i| (a.2[i] as f64 * (1.0-t) + b.2[i] as f64 * t) / 16.0)
    };
    let a = sample(lo);
    let b = sample(hi);
    let t = if hi > lo { (note - lo as f64) / (hi-lo) as f64 } else { 0.0 };
    let distance = (note - note.clamp(lo as f64,hi as f64)).abs();
    let fade = 1.0 / (1.0 + (distance / 4.0).powi(2));
    std::array::from_fn(|i| fade * (a[i]*(1.0-t) + b[i]*t))
}

// Some models supply their own room, stereo stage and articulation.
// Use only the residual radiation filters for these.
const fn dry(id: &'static str) -> Voicing {
    Voicing { id, gain: [0.; REGIONS], notes: &[], soft: [0.; REGIONS], loud: [0.; REGIONS],
        mid: 90., harm: &[], harm_soft: [0.; HARMONICS], harm_loud: [0.; HARMONICS],
        onset: [[0.; 4]; 3], speaks: 0., stop: [0.; 8], sway: [0.; 3],
        air: 0., room: [0.; 6], set: &[] }
}
static BODY_ONLY: &[Voicing] = &[dry("erhu"), dry("honky_tonk")];

#[path = "freereed_voicing.rs"]
mod freereed_voicing;

pub fn table(id: &str) -> Option<&'static Voicing> {
    // instruments without a reference of their own borrow their nearest relative's
    let id = match id {
        "eb_clarinet" => "bb_clarinet",
        "musicman" => "j_bass",
        other => other,
    };
    freereed_voicing::FIELD.iter().chain(tables::VOICINGS).chain(BODY_ONLY).find(|v| v.id == id)
}

#[derive(Clone, Copy, Default)]
struct Region {
    b: f64,
    a1: f64,
    a2: f64,
    z: [[f64; 2]; 2],
    db: f64,
    goal: f64,
    c: f64,
    dc: f64,
}

impl Region {
    fn new(hz: f64, fs: f64) -> Self {
        let w = TAU * hz / fs;
        let al = w.sin() / (2.0 * Q);
        Self { b: al / (1.0 + al), a1: -2.0 * w.cos() / (1.0 + al), a2: (1.0 - al) / (1.0 + al), ..Self::default() }
    }
    /// Level at frequency f of `1 + (g - 1) band(f)`, dB.
    fn response(&self, f: f64, fs: f64, db: f64) -> f64 {
        let w = TAU * f / fs;
        let (c1, s1, c2, s2) = (w.cos(), -w.sin(), (2.0 * w).cos(), -(2.0 * w).sin());
        let (nr, ni) = (self.b * (1.0 - c2), -self.b * s2);
        let (dr, di) = (1.0 + self.a1 * c1 + self.a2 * c2, self.a1 * s1 + self.a2 * s2);
        let m = dr * dr + di * di;
        let (hr, hi) = ((nr * dr + ni * di) / m, (ni * dr - nr * di) / m);
        let k = 10f64.powf(db / 20.0) - 1.0;
        10.0 * ((1.0 + k * hr).powi(2) + (k * hi).powi(2)).max(1e-12).log10()
    }
}

/// Radix-2 FFT, in place.
fn fft(re: &mut [f64], im: &mut [f64], inverse: bool) {
    let n = re.len();
    let mut j = 0;
    for i in 1..n {
        let mut bit = n >> 1;
        while j & bit != 0 {
            j ^= bit;
            bit >>= 1;
        }
        j |= bit;
        if i < j {
            re.swap(i, j);
            im.swap(i, j);
        }
    }
    let mut len = 2;
    while len <= n {
        let a = TAU / len as f64 * if inverse { 1.0 } else { -1.0 };
        for k in 0..len / 2 {
            let (s, c) = (a * k as f64).sin_cos();
            for i in (k..n).step_by(len) {
                let h = i + len / 2;
                let (x, y) = (re[h] * c - im[h] * s, re[h] * s + im[h] * c);
                (re[h], im[h]) = (re[i] - x, im[i] - y);
                re[i] += x;
                im[i] += y;
            }
        }
        len <<= 1;
    }
    if inverse {
        re.iter_mut().chain(im.iter_mut()).for_each(|x| *x /= n as f64);
    }
}

const TAPS: usize = 1024;
const NFFT: usize = 4096;

/// Minimum-phase filter with the given levels (dB) at multiples of f0, flat below the first; time-reversed.
fn harmonic_filter(db: &[f64; HARMONICS], f0: f64, fs: f64, scratch: &mut [f64], out: &mut [f32]) {
    let (re, im) = scratch.split_at_mut(NFFT);
    im.fill(0.0);
    for i in 0..=NFFT / 2 {
        let h = i as f64 * fs / NFFT as f64 / f0 - 1.0;
        let k = h.floor().max(0.0) as usize;
        let l = if h <= 0.0 {
            db[0]
        } else if k + 1 < HARMONICS {
            let x = h - k as f64;
            let x = x * x * (3.0 - 2.0 * x);
            db[k] * (1.0 - x) + db[k + 1] * x
        } else {
            db[HARMONICS - 1] * (1.0 - (h - HARMONICS as f64 + 1.0) / 16.0).clamp(0.0, 1.0)
        };
        re[i] = l * LN_10 / 20.0;
        re[(NFFT - i) % NFFT] = re[i];
    }
    // folding the cepstrum turns the log magnitude into its minimum-phase response
    fft(re, im, true);
    for i in 1..NFFT / 2 {
        re[i] *= 2.0;
        re[NFFT - i] = 0.0;
    }
    im.fill(0.0);
    fft(re, im, false);
    for (r, i) in re.iter_mut().zip(im.iter_mut()) {
        let m = r.exp();
        (*r, *i) = (m * i.cos(), m * i.sin());
    }
    fft(re, im, true);
    let from = TAPS * 3 / 4;
    for (i, tap) in out.iter_mut().rev().enumerate() {
        let window = if i < from { 1.0 } else {
            0.5 + 0.5 * (PI * (i - from) as f64 / (TAPS / 4) as f64).cos()
        };
        *tap = (re[i] * window) as f32;
    }
}

/// The harmonic filter in use and the one fading out.
struct Comb {
    scratch: Vec<f64>,
    ready: bool,
    now: Vec<f32>,
    old: Vec<f32>,
    mix: f32,
    step: f32,
    hist: [Vec<f32>; 2],
    at: usize,
}

impl Comb {
    fn new(fs: f64) -> Self {
        Self {
            scratch: vec![0.0; 2 * NFFT], ready: false,
            now: vec![0.0; TAPS], old: vec![0.0; TAPS],
            mix: 1.0, step: (1.0 / (0.020 * fs)) as f32,
            hist: [vec![0.0; 2 * TAPS], vec![0.0; 2 * TAPS]], at: 0,
        }
    }

    fn retarget(&mut self, db: &[f64; HARMONICS], f0: f64, fs: f64) {
        // Convolution is linear. Freeze the audible blend before retargeting
        // so even a pressure move halfway through a slur cannot jump.
        if self.mix >= 1.0 {
            std::mem::swap(&mut self.old, &mut self.now);
        } else {
            for (old, new) in self.old.iter_mut().zip(&self.now) {
                *old += (*new - *old) * self.mix;
            }
        }
        harmonic_filter(db, f0, fs, &mut self.scratch, &mut self.now);
        self.mix = if self.ready { 0.0 } else { 1.0 };
        self.ready = true;
    }

    fn dot(h: &[f32], x: &[f32]) -> f32 {
        let mut a = [0f32; 16];
        for (p, q) in h.chunks_exact(16).zip(x.chunks_exact(16)) {
            for j in 0..16 {
                a[j] += p[j] * q[j];
            }
        }
        a.iter().sum()
    }
    fn run(&mut self, l: &mut [f32], r: &mut [f32]) {
        if !self.ready { return; }
        for (x, y) in l.iter_mut().zip(r.iter_mut()) {
            // the history is written twice, so a filter always sees one straight run of samples
            for (h, v) in self.hist.iter_mut().zip([*x, *y]) {
                h[self.at] = v;
                h[self.at + TAPS] = v;
            }
            let s = self.at + 1;
            let (a, b) = (&self.hist[0][s..s + TAPS], &self.hist[1][s..s + TAPS]);
            (*x, *y) = (Self::dot(&self.now, a), Self::dot(&self.now, b));
            if self.mix < 1.0 {
                let (p, q) = (Self::dot(&self.old, a), Self::dot(&self.old, b));
                *x = p + (*x - p) * self.mix;
                *y = q + (*y - q) * self.mix;
                self.mix = (self.mix + self.step).min(1.0);
            }
            self.at = (self.at + 1) & (TAPS - 1);
        }
    }
}

const LINE: usize = 8192;
/// Early reflections, ms, left and right.
const REFLECT: [[f64; 4]; 2] = [[2.9, 6.3, 11.9, 19.1], [3.7, 7.9, 10.3, 22.7]];
const SIGN: [[f32; 4]; 2] = [[1.0, -0.8, 0.7, -0.6], [-1.0, 0.8, 0.7, -0.6]];
const SPREAD: [f64; 3] = [31.0, 73.0, 127.0];

/// Dispersion and slowly moving early reflections.
struct Air {
    g: f32,
    ap: [[Vec<f32>; 3]; 2],
    ap_at: [usize; 3],
    level: f32,
    reach: f64,
    line: [Vec<f32>; 2],
    at: usize,
    w: [[[f64; 2]; 4]; 2],
    base: [[f64; 4]; 2],
    d: [[f64; 4]; 2],
    dd: [[f64; 4]; 2],
    pole: f64,
    norm: f64,
    rng: u64,
    left: usize,
}

impl Air {
    /// The reflections drift as twice-smoothed noise of unit variance with this corner frequency.
    fn rate(&mut self, hz: f64, fs: f64) {
        let p = (-TAU * hz.max(0.1) * STEP as f64 / fs).exp();
        self.pole = p;
        self.norm = ((1.0 - p * p).powi(3) / (1.0 + p * p)).sqrt() / (1.0 - p).powi(2);
    }

    fn new(v: &Voicing, fs: f64, seed: u64) -> Self {
        let base = REFLECT.map(|c| c.map(|ms| (ms * 1e-3 * fs).min(LINE as f64 - 400.0)));
        let mut air = Self {
            g: v.air,
            ap: std::array::from_fn(|_| std::array::from_fn(|i| vec![0f32; ((SPREAD[i] * fs / 48_000.0) as usize).max(1)])),
            ap_at: [0; 3],
            level: v.sway[0] * 0.5,
            reach: (v.sway[1] as f64 * 1e-3 * fs).min(120.0),
            line: [vec![0.0; LINE], vec![0.0; LINE]],
            at: 0,
            w: [[[0.0; 2]; 4]; 2],
            base,
            d: base,
            dd: [[0.0; 4]; 2],
            pole: 0.0,
            norm: 1.0,
            left: 0,
            rng: seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1,
        };
        air.rate(v.sway[2] as f64, fs);
        air
    }

    fn drift(&mut self) {
        let (p, q) = (self.pole, 1.0 - self.pole);
        for c in 0..2 {
            for j in 0..4 {
                let mut z = self.rng;
                z ^= z << 13;
                z ^= z >> 7;
                z ^= z << 17;
                self.rng = z;
                let x = ((z >> 11) as f64 / (1u64 << 53) as f64 - 0.5) * 12f64.sqrt();
                let w = &mut self.w[c][j];
                w[0] = p * w[0] + q * x;
                w[1] = p * w[1] + q * w[0];
                let to = self.base[c][j] + self.reach * (w[1] * self.norm).clamp(-2.5, 2.5);
                self.dd[c][j] = (to.max(2.0) - self.d[c][j]) / STEP as f64;
            }
        }
    }

    fn run(&mut self, l: &mut [f32], r: &mut [f32], sway_scale: f32) {
        let sway_level = self.level * sway_scale;
        for (x, y) in l.iter_mut().zip(r.iter_mut()) {
            let mut v = [*x, *y];
            if self.g > 0.0 {
                for i in 0..3 {
                    let k = self.ap_at[i];
                    for c in 0..2 {
                        let z = self.ap[c][i][k];
                        let w = v[c] + self.g * z;
                        self.ap[c][i][k] = w + 1e-20;
                        v[c] = z - self.g * w;
                    }
                    self.ap_at[i] = if k + 1 == self.ap[0][i].len() { 0 } else { k + 1 };
                }
            }
            if sway_level > 0.0 {
                if self.left == 0 {
                    self.drift();
                    self.left = STEP;
                }
                self.left -= 1;
                for c in 0..2 {
                    self.line[c][self.at] = v[c];
                    let mut e = 0.0;
                    for j in 0..4 {
                        let d = self.d[c][j];
                        self.d[c][j] += self.dd[c][j];
                        let i = d as usize;
                        let f = (d - i as f64) as f32;
                        let (a, b) = (self.line[c][(self.at + LINE - i) & (LINE - 1)], self.line[c][(self.at + LINE - i - 1) & (LINE - 1)]);
                        e += SIGN[c][j] * (a + (b - a) * f);
                    }
                    v[c] += sway_level * e;
                }
                self.at = (self.at + 1) & (LINE - 1);
            }
            (*x, *y) = (v[0], v[1]);
        }
    }
}

/// Delay times of the room's eight paths, ms: no common factor, so no ringing.
const PATHS: [f64; 8] = [29.7, 37.1, 41.1, 43.7, 53.3, 61.9, 71.3, 83.9];

/// A room measured by how fast three parts of the spectrum fade. Eight delays exchange their energy
/// without loss, each loses what its length says it should, and each slowly changes length: air and
/// walls are never still, and that movement is what makes a tail wave instead of ring.
struct Room {
    p: [f32; 6],
    fs: f64,
    line: [Vec<f32>; 8],
    at: usize,
    /// Per path: mid gain, low and high corrections, and their one-pole states.
    g: [[f32; 3]; 8],
    lo: [f32; 8],
    hi: [f32; 8],
    k: [f32; 2],
    tone: [f32; 2],
    phase: [f64; 8],
    d: [f64; 8],
    dd: [f64; 8],
    left: usize,
}

impl Room {
    fn new(p: [f32; 6], fs: f64) -> Self {
        let mut s = Self {
            p,
            fs,
            line: std::array::from_fn(|_| vec![0.0; 8192]),
            at: 0,
            g: [[0.0; 3]; 8],
            lo: [0.0; 8],
            hi: [0.0; 8],
            k: [1.0 - (-TAU as f32 * 250.0 / fs as f32).exp(), 1.0 - (-TAU as f32 * 4000.0 / fs as f32).exp()],
            tone: [0.0; 2],
            phase: std::array::from_fn(|i| i as f64 * 2.399),
            d: PATHS.map(|ms| ms * 1e-3 * fs),
            dd: [0.0; 8],
            left: 0,
        };
        s.set(p);
        s
    }

    fn set(&mut self, p: [f32; 6]) {
        self.p = p;
        let t = (p[1] as f64).max(0.05);
        for i in 0..8 {
            let g = |t: f64| 10f64.powf(-3.0 * PATHS[i] * 1e-3 / t.max(0.03)) as f32;
            self.g[i] = [g(t), g(t * p[2] as f64), g(t * p[3] as f64)];
        }
    }

    fn step(&mut self) {
        for i in 0..8 {
            // two incommensurate swings per path, 0.1 to 0.7 Hz
            self.phase[i] += TAU * (0.11 + 0.047 * i as f64) * STEP as f64 / self.fs;
            let w = 0.7 * self.phase[i].sin() + 0.3 * (self.phase[i] * 1.618 + 1.0).sin();
            let to = (PATHS[i] + self.p[5] as f64 * w) * 1e-3 * self.fs;
            self.dd[i] = (to - self.d[i]) / STEP as f64;
        }
    }

    fn run(&mut self, l: &mut [f32], r: &mut [f32], wet_scale: f32) {
        let wet = self.p[0] * wet_scale;
        let bright = 10f32.powf(self.p[4] / 20.0) - 1.0;
        for (x, y) in l.iter_mut().zip(r.iter_mut()) {
            if self.left == 0 {
                self.step();
                self.left = STEP;
            }
            self.left -= 1;
            let mut v = [0f32; 8];
            for i in 0..8 {
                self.d[i] += self.dd[i];
                let k = self.d[i] as usize;
                let f = (self.d[i] - k as f64) as f32;
                let b = &self.line[i];
                let z = b[(self.at + 8192 - k) & 8191] * (1.0 - f) + b[(self.at + 8191 - k) & 8191] * f;
                // three-way loss: below 250 Hz, middle, above 4 kHz
                self.lo[i] += self.k[0] * (z - self.lo[i]);
                self.hi[i] += self.k[1] * (z - self.hi[i]);
                let g = self.g[i];
                v[i] = g[1] * self.lo[i] + g[0] * (self.hi[i] - self.lo[i]) + g[2] * (z - self.hi[i]);
            }
            let inp = [*x, *y];
            let mut e = [0f32; 2];
            for c in 0..2 {
                self.tone[c] += 0.28 * (inp[c] - self.tone[c]);
                e[c] = inp[c] + bright * (inp[c] - self.tone[c]);
            }
            let out = [v[0] - v[2] + v[4] - v[6], v[1] - v[3] + v[5] - v[7]];
            // Householder mixing: everything minus a quarter of the sum
            let s = 0.25 * v.iter().sum::<f32>();
            for i in 0..8 {
                self.line[i][self.at] = v[i] - s + 0.35 * e[i & 1] + 1e-20;
            }
            self.at = (self.at + 1) & 8191;
            *x += wet * out[0];
            *y += wet * out[1];
        }
    }
}

/// During a slur, sustain a fraction of the preceding radiated energy
/// until the next resonance speaks. Track both channels together, leaving
/// separately tongued attacks, rests and the steady dynamic untouched.
struct BellCarry {
    power: f32,
    prior: f32,
    amount: f32,
    gain: f32,
    sense: f32,
    fade: f32,
    smooth: f32,
}

impl BellCarry {
    fn new(fs: f64) -> Self {
        let rate = |ms: f64| (1.0 - (-1000.0 / (ms * fs)).exp()) as f32;
        Self { power: 0., prior: 0., amount: 0., gain: 1.,
            sense: rate(9.), fade: rate(166.), smooth: rate(6.) }
    }

    fn for_instrument(fs: f64, id: &str) -> Self {
        let mut carry = Self::new(fs);
        if matches!(id, "bass_tuba" | "solo_bass" | "sec_bass" | "bass_flute" | "contrabassoon") {
            // Integrate over the longer pressure cycles of the lowest register.
            carry.sense = (1.0 - (-1.0 / (0.014 * fs)).exp()) as f32;
            carry.fade = (1.0 - (-1.0 / (0.225 * fs)).exp()) as f32;
        } else if id == "tenor_sax" {
            // Connect the first few reed cycles, then give control back
            // to the player's pressure curve before the next accent.
            carry.sense = (1.0 - (-1.0 / (0.015 * fs)).exp()) as f32;
            carry.fade = (1.0 - (-1.0 / (0.048 * fs)).exp()) as f32;
        } else if id == "english_horn" {
            carry.fade = (1.0 - (-1.0 / (0.085 * fs)).exp()) as f32;
        }
        carry
    }

    fn change(&mut self, connected: bool) {
        self.prior = self.power;
        self.amount = if connected && self.power > 1e-6 { 1.0 } else { 0.0 };
    }

    fn run(&mut self, l: &mut [f32], r: &mut [f32]) {
        for (a, b) in l.iter_mut().zip(r) {
            let energy = 0.5 * (*a * *a + *b * *b);
            self.power += self.sense * (energy - self.power);
            if self.power < 1e-24 { self.power = 0.; }
            if self.amount > 0.0001 || (self.gain - 1.).abs() > 0.0001 {
                let ratio = ((self.prior + 1e-6) / (self.power + 1e-6)).sqrt();
                let target = 1.0 + self.amount * (ratio.clamp(0.53, 1.58) - 1.0);
                self.gain += self.smooth * (target - self.gain);
                self.amount -= self.fade * self.amount;
                *a *= self.gain;
                *b *= self.gain;
            } else {
                self.gain = 1.0;
                self.amount = 0.0;
            }
        }
    }
}

/// Any engine, heard through its voicing.
pub struct Voiced {
    response: phrase_radiation::Response,
    v: &'static Voicing,
    inner: Box<dyn PmsInstrument>,
    fs: f64,
    /// Section gains per dB of wanted curve (the regions overlap).
    solve: [[f64; REGIONS]; REGIONS],
    r: Vec<Region>,
    comb: Option<Comb>,
    air: Air,
    room: Room,
    space_floor: AcousticSpaceFloor,
    note: f64,
    follows_expression: bool,
    strength: f64,
    expr: f64,
    /// Dynamic the current harmonic filter was made for.
    fitted: f64,
    held: i32,
    // Last-key priority follows the sounding pitch, including a return
    // to a finger held down beneath a trill. Allocated once at creation.
    line: Option<Vec<(u8, u8)>>,
    /// Seconds since the last tongued (not slurred) note.
    since: f64,
    /// Seconds since the last key was let go; negative while one is held.
    let_go: f64,
    bell: Option<BellCarry>,
    short_lift: bool,
    release_pos: usize,
    gain: f32,
    /// Per-note level trim (`note_trim.rs`): now and where it is going, linear.
    trim: f32,
    trim_to: f32,
    /// Samples until the next step, whatever block size the host uses.
    left: usize,
}

impl Voiced {
    pub fn wrap(mut inner: Box<dyn PmsInstrument>, v: &'static Voicing, fs: f64, seed: u64) -> Self {
        for (id, x) in v.set {
            inner.set_control(id, *x as f64);
        }
        let r: Vec<Region> = HZ.iter().filter(|&&h| h < 0.4 * fs).map(|&h| Region::new(h, fs)).collect();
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
        let expr = inner.get_control("expression").map_or(v.mid as f64, |x| 127.0 * x);
        let def = crate::suite::InstrumentDef::find(v.id);
        let short_lift = def.is_some_and(|d| matches!(d.family, "reeds" | "flutes"))
            && v.id != "tenor_sax";
        let line = def
            .filter(|d| matches!(d.family, "strings" | "brass" | "reeds" | "flutes"))
            .map(|_| Vec::with_capacity(128));
        let comb = (!v.harm.is_empty() || !partial_balance::curve(v.id).is_empty())
            .then(|| Comb::new(fs));
        let bell = def.filter(|d| matches!(d.family, "brass" | "strings" | "flutes" | "reeds") && !matches!(v.id, "solo_violin" | "solo_cello"))
            .map(|_| BellCarry::for_instrument(fs, v.id));
        let space_floor = AcousticSpaceFloor::new(
            SpaceFloorProfile::OutdoorAir,
            fs,
            seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ 0x5A17_F100,
        );
        let mut s = Self { bell, short_lift, line, response: phrase_radiation::Response::new(v.id,fs), v, inner, fs, solve: inv, r, comb, air: Air::new(v, fs, seed), room: Room::new(v.room, fs), space_floor, note: 60.0, follows_expression: false, strength: expr, expr, fitted: expr, held: 0, since: 1.0, let_go: 9.0, release_pos: 0, gain: 1.0, trim: 1.0, trim_to: 1.0, left: 0 };
        s.trim_to = s.note_trim();
        s.trim = s.trim_to;
        s.aim();
        for x in &mut s.r {
            x.db = x.goal;
            x.c = 10f64.powf(x.db / 20.0) - 1.0;
        }
        s
    }

    fn note_trim(&self) -> f32 {
        let mut db = note_trim::note_trim_db(self.v.id, self.note);
        if self.v.id == "flute" {
            let register = ((self.note - 73.0) / 6.0).clamp(0.0, 1.0)
                * ((84.0 - self.note) / 5.0).clamp(0.0, 1.0);
            db += 3.0 * register;
        }
        10f64.powf(db / 20.0) as f32
    }

    /// Section gains for the current note and dynamic.
    fn aim(&mut self) {
        let mode = if self.v.id == "honky_tonk" {
            let sustain = self.inner.get_control("sustain_pedal").unwrap_or(0.0);
            let soft = self.inner.get_control("una_corda").unwrap_or(0.0);
            if soft >= 0.5 { 3 } else { (2.0 * sustain).round() as u8 }
        } else {
            (6.0 * self.inner.get_control("articulation").unwrap_or(0.0)).round() as u8
        };
        let voices = if self.single_line() { self.held.min(1) } else { self.held };
        self.response.aim(self.note, self.strength, mode, voices);
        let n = self.r.len();
        let correction = radiation(self.v.id);
        let want: [f64; REGIONS] = std::array::from_fn(|k| if k < n { self.v.region(self.note, self.expr, k) + correction[k] } else { 0.0 });
        let residual = interpolate(body_radiation::curve(self.v.id), self.note, self.strength);
        for ((s, row), db) in self.r.iter_mut().zip(&self.solve).zip(residual) {
            s.goal = (db + row.iter().zip(&want).map(|(a, b)| a * b).sum::<f64>()).clamp(-20.0, 20.0);
        }
    }

    /// Fade to the harmonic filter of the current note.
    fn refit(&mut self) {
        if self.v.harm.is_empty() && partial_balance::curve(self.v.id).is_empty() {
            return;
        }
        self.fitted = self.expr;
        let partials = interpolate(partial_balance::curve(self.v.id), self.note, self.strength);
        let db: [f64; HARMONICS] = std::array::from_fn(|k| {
            let base = self.v.harmonic(self.note, self.expr, k);
            (base + partials.get(k).copied().unwrap_or(0.0)).clamp(-18.0, 15.0)
        });
        if let Some(c) = &mut self.comb {
            c.retarget(&db, 440.0 * 2f64.powf((self.note - 69.0) / 12.0), self.fs);
        }
    }

    fn single_line(&self) -> bool {
        self.line.is_some() && self.inner.get_control("polyphony").unwrap_or(0.0) < 0.5
    }

    /// Smoothly attenuate Voiced::Air stereo sway and Voiced::Room wet level when the inner
    /// instrument's `room` (or `ambience`) control is in dry spot-mic / anechoic mode
    /// (`<= 0.01` -> `0.0`, `>= 0.05` -> `1.0`, smooth cubic ramp in between).
    #[inline]
    fn spatial_scale(&self) -> f32 {
        let Some(room) = self
            .inner
            .get_control("room")
            .or_else(|| self.inner.get_control("ambience"))
        else {
            return 1.0;
        };
        if room <= 0.01 {
            0.0
        } else if room >= 0.05 {
            1.0
        } else {
            let t = ((room - 0.01) / 0.04) as f32;
            t * t * (3.0 - 2.0 * t)
        }
    }

    fn finger(&mut self, note: u8, velocity: u8) {
        self.note = note as f64;
        self.strength = if self.follows_expression { self.expr } else { velocity as f64 };
        self.trim_to = self.note_trim();
        self.aim();
        self.refit();
    }

    fn lift(&mut self, note: u8) {
        if let Some(line) = &mut self.line {
            let Some(pos) = line.iter().position(|p| p.0 == note) else { return; };
            line.remove(pos);
            self.held = line.len() as i32;
            if let Some(&(pitch, velocity)) = line.last() {
                if self.note != pitch as f64 {
                    let mono = self.single_line();
                    if let Some(bell) = &mut self.bell { bell.change(mono); }
                    self.finger(pitch, velocity);
                } else if !self.single_line() && self.held == 1 {
                    self.aim();
                }
                return;
            }
        }
        self.held = (self.held - 1).max(0);
        if self.held == 0 && self.let_go < 0.0 {
            self.let_go = 0.0;
            self.release_pos = 0;
        }
    }

    /// The dynamic moved: new region gains, and a new filter once it is worth one and the last fade is done.
    fn swell(&mut self, expr: f64) {
        self.follows_expression = true;
        self.strength = expr;
        self.expr = expr;
        self.aim();
        if (self.expr - self.fitted).abs() > 6.0 && self.comb.as_ref().is_some_and(|c| c.ready && c.mix >= 1.0) {
            self.refit();
        }
    }

    fn release_gain(&self, t: f64) -> f32 {
        let db = if t < 0.0 || t >= STOPS[7] + 0.1 {
            0.0
        } else if t >= STOPS[7] {
            self.v.stop[7] as f64 * (1.0 - (t - STOPS[7]) / 0.1)
        } else {
            let k = STOPS.iter().rposition(|&s| s <= t).unwrap_or(0);
            let x = (t - STOPS[k]) / (STOPS[k + 1] - STOPS[k]);
            self.v.stop[k] as f64 * (1.0 - x) + self.v.stop[k + 1] as f64 * x
        };
        let weight = if self.line.is_none() || t < 0.0 || t >= 0.038 {
            1.0
        } else {
            let ramp = if self.short_lift { 0.005 } else { 0.038 };
            (t / ramp).min(1.0)
        };
        10f64.powf(db * weight / 20.0) as f32
    }

    fn step(&mut self) {
        self.since += STEP as f64 / self.fs;
        let since = (self.since - self.v.speaks as f64).max(0.0);
        let k = KNOTS.iter().rposition(|&t| t <= since).unwrap_or(0);
        for (i, s) in self.r.iter_mut().enumerate() {
            // a new fingering settles in about 12 ms
            s.db += (s.goal - s.db) * 0.055;
            let mut add = 0.0;
            if k + 1 < KNOTS.len() {
                let t = &self.v.onset[if HZ[i] < 700.0 { 0 } else if HZ[i] < 2600.0 { 1 } else { 2 }];
                let x = (since - KNOTS[k]) / (KNOTS[k + 1] - KNOTS[k]);
                add = t[k] as f64 * (1.0 - x) + t.get(k + 1).map_or(0.0, |&v| v as f64) * x;
            }
            s.dc = (10f64.powf((s.db + add) / 20.0) - 1.0 - s.c) / STEP as f64;
        }
        if self.let_go >= 0.0 {
            self.let_go += STEP as f64 / self.fs;
        }
    }
}

impl PmsInstrument for Voiced {
    fn breath_intake(&mut self, gap_sec: f64, intensity: f64) {
        self.inner.breath_intake(gap_sec, intensity);
    }

    fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 { return self.note_off(note); }
        let note = note & 127;
        let mono = self.bell.is_some() && self.single_line();
        if let Some(bell) = &mut self.bell {
            bell.change(mono && self.note != note as f64 && (self.held > 0 || self.let_go < 0.018));
        }
        if self.held == 0 && (!self.single_line() || self.let_go >= 0.035) {
            self.since = 0.0;
        }
        if let Some(line) = &mut self.line {
            line.retain(|p| p.0 != note);
            line.push((note, velocity));
            self.held = line.len() as i32;
        } else {
            self.held += 1;
        }
        let fresh_bow = self.let_go > 1.0 && (self.v.id.starts_with("solo_") || self.v.id.starts_with("sec_"));
        self.let_go = -1.0;
        self.finger(note, velocity);
        if fresh_bow { self.trim = self.trim_to; }
        self.inner.note_on(note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        self.lift(note);
        self.inner.note_off(note);
    }
    fn note_off_velocity(&mut self, note: u8, velocity: u8) {
        self.lift(note);
        self.inner.note_off_velocity(note, velocity);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        self.inner.control_change(cc, value);
        if cc == 11 {
            self.swell(value as f64);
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
        // calibration hooks for tools/clone.py: v.air, v.sway, v.reach, v.rate
        if let Some(h) = id.strip_prefix("v.") {
            match h {
                "air" => self.air.g = norm as f32,
                "sway" => self.air.level = norm as f32 * 0.5,
                "reach" => self.air.reach = (norm * 1e-3 * self.fs).min(120.0),
                "rate" => self.air.rate(norm, self.fs),
                h if h.starts_with("room") => {
                    let mut p = self.room.p;
                    match h[4..].parse::<usize>() {
                        Ok(k) if k < 6 => p[k] = norm as f32,
                        _ => return false,
                    }
                    self.room.set(p);
                }
                _ => return false,
            }
            return true;
        }
        if id == "expression" {
            self.swell(127.0 * norm);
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
        self.response.clear();
        if let Some(bell) = &mut self.bell { *bell = BellCarry::for_instrument(self.fs, self.v.id); }
        for s in &mut self.r {
            s.z = [[0.0; 2]; 2];
        }
        self.held = 0;
        if let Some(line) = &mut self.line { line.clear(); }
        self.let_go = 9.0;
        self.gain = 1.0;
        self.release_pos = 0;
        if let Some(c) = &mut self.comb {
            c.hist.iter_mut().for_each(|h| h.fill(0.0));
        }
        self.room.line.iter_mut().for_each(|h| h.fill(0.0));
        self.air.line.iter_mut().chain(self.air.ap.iter_mut().flatten()).for_each(|h| h.fill(0.0));
        self.space_floor.reset();
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        self.inner.render(out_l, out_r);
        let len = out_l.len().min(out_r.len());
        let mut at = 0;
        while at < len {
            if self.left == 0 {
                self.step();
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
        if let Some(c) = &mut self.comb {
            c.run(&mut out_l[..len], &mut out_r[..len]);
        }
        let spatial = self.spatial_scale();
        // Avoid double-spatializing early reflections when the inner engine already runs
        // StageAmbience at moderate-to-high room amount (> 0.15).
        let sway_scale = if self.room.p[0] <= 0.0 {
            if let Some(r) = self
                .inner
                .get_control("room")
                .or_else(|| self.inner.get_control("ambience"))
            {
                let taper = ((r - 0.08) / 0.45).clamp(0.0, 1.0) as f32;
                spatial * (1.0 - 0.75 * taper)
            } else {
                spatial
            }
        } else {
            spatial
        };
        if self.air.g > 0.0 || self.air.level * sway_scale > 0.0 {
            self.air.run(&mut out_l[..len], &mut out_r[..len], sway_scale);
        }
        if self.trim != 1.0 || self.trim_to != 1.0 {
            // a new note's level is reached in about 10 ms, like the region gains
            let q = (1.0 / (0.01 * self.fs)) as f32;
            for (x, y) in out_l[..len].iter_mut().zip(out_r[..len].iter_mut()) {
                self.trim += (self.trim_to - self.trim) * q;
                *x *= self.trim;
                *y *= self.trim;
            }
        }
        if self.room.p[0] * spatial > 0.0 {
            self.room.run(&mut out_l[..len], &mut out_r[..len], spatial);
        }
        // Wired outdoor AcousticSpaceFloor for large-hall / open-air spaces (room >= 0.58).
        // Strictly exact 0.0 for dry/anechoic (room <= 0.05) and studio booth (room <= 0.55)
        // so dry spot-mic renders stay 100% bit-dry and zero-noise.
        let room_ctl = self
            .inner
            .get_control("room")
            .or_else(|| self.inner.get_control("ambience"))
            .unwrap_or(0.0);
        if room_ctl > 0.55 {
            let t = ((room_ctl - 0.55) / 0.30).clamp(0.0, 1.0);
            let smooth = t * t * (3.0 - 2.0 * t);
            // Bounded strictly < -46 dBFS RMS; eliminates digital dead-silence gaps in outdoor captures
            self.space_floor.set_level(smooth.clamp(0.0, 1.0));
        } else {
            self.space_floor.set_level(0.0);
        }
        for (l, r) in out_l[..len].iter_mut().zip(&mut out_r[..len]) {
            let (fl, fr) = self.space_floor.tick_stereo();
            if fl != 0.0 || fr != 0.0 {
                // Calibrated outdoor air bed (~ -51 dBFS raw at room=0.72, strictly < -46 dBFS)
                let gain = 3.8_f64;
                *l += (fl * gain).clamp(-0.015, 0.015) as f32;
                *r += (fr * gain).clamp(-0.015, 0.015) as f32;
            }
        }
        if self.v.stop.iter().any(|&x| x != 0.0) {
            if self.line.is_some() {
                // The release curve includes measured tongue and bow lifts.
                // Ramp into it, rather than cutting the room by up to 18 dB
                // on the first frame of even a momentary key gap.
                let tau = if self.short_lift { 0.003 } else { 0.009 };
                let q = (1.0 - (-1.0 / (tau * self.fs)).exp()) as f32;
                let mut target = if self.let_go < 0.0 { 1.0 } else {
                    self.release_gain((self.release_pos / STEP * STEP) as f64 / self.fs)
                };
                for (x, y) in out_l[..len].iter_mut().zip(&mut out_r[..len]) {
                    if self.let_go >= 0.0 && self.release_pos < (0.37 * self.fs) as usize {
                        if self.release_pos % STEP == 0 {
                            target = self.release_gain(self.release_pos as f64 / self.fs);
                        }
                        self.release_pos += 1;
                    }
                    self.gain += (target - self.gain) * q;
                    *x *= self.gain;
                    *y *= self.gain;
                }
            } else {
                let to = self.release_gain(self.let_go);
                let q = (1.0 / (0.002 * self.fs)) as f32;
                for (x, y) in out_l[..len].iter_mut().zip(&mut out_r[..len]) {
                    self.gain += (to - self.gain) * q;
                    *x *= self.gain;
                    *y *= self.gain;
                }
            }
        }
        // Match the measured stereo field without changing the mono sum.
        // Limit widening to 4 dB even for very distant microphone pairs.
        let width = match self.v.id {
            "sec_violin" => 1.18,
            "sec_cello" => 1.26,
            "solo_violin" => 0.82,
            "solo_viola" => 0.68,
                "solo_bass" | "sec_viola" => 1.12,
            "sec_bass" => 0.80,
            "pipe_organ" => 1.18,
            "marimba" | "vibraphone" | "tubular_bells" | "congas"
            | "harpsichord" | "timpani" | "xylophone" => 1.55,
            _ => 1.0,
        };
        if width != 1.0 {
            for (l, r) in out_l.iter_mut().zip(out_r.iter_mut()) {
                let delta = (width - 1.0) * 0.5 * (*l - *r);
                *l += delta;
                *r -= delta;
            }
        }
        self.response.render(&mut out_l[..len], &mut out_r[..len]);
        if let Some(bell) = &mut self.bell {
            bell.run(&mut out_l[..len], &mut out_r[..len]);
        }
        // Reserve headroom before the safety knee so the two quill
        // choirs and kettle attack can add without flattening the peak.
        let headroom = match self.v.id {
            "harpsichord" => 0.36,
            "timpani" => 0.8,
            _ => 1.0,
        };
        for y in out_l.iter_mut().chain(out_r.iter_mut()) {
            *y *= headroom;
            let a = y.abs();
            if a > 0.85 {
                *y = y.signum() * (0.85 + 0.14 * ((a - 0.85) / 0.14).tanh());
            }
        }
    }
}


#[cfg(test)]
mod calibration_tests {
    use super::*;

    #[test]
    fn connected_fingers_follow_the_held_key_without_restarting_attack() {
        for id in ["solo_violin", "sec_violin", "tenor_sax", "bb_trumpet", "flute"] {
            let def = crate::suite::InstrumentDef::find(id).unwrap();
            let mut v = Voiced::wrap(def.engine(48000., 7), table(id).unwrap(), 48000., 7);
            v.note_on(67, 70);
            v.render(&mut [0.; 2048], &mut [0.; 2048]);
            v.note_on(69, 89);
            v.note_off(65);
            assert_eq!(v.held, 2);
            v.note_off(69);
            assert_eq!(v.note, 67.);
            assert_eq!(v.held, 1);
            v.note_on(67, 95);
            v.note_off(67);
            v.render(&mut [0.; 240], &mut [0.; 240]);
            assert!((v.gain - 1.).abs() < if v.short_lift { 0.7 } else { 0.05 });
            v.note_on(71, 88);
            assert!(v.since > 0.04);
            v.note_off(71);
            v.render(&mut [0.; 2600], &mut [0.; 2600]);
            v.note_on(69, 88);
            assert_eq!(v.since, 0.);
            v.panic();
            assert_eq!(v.held, 0);
            assert!(v.line.as_ref().unwrap().is_empty());
        }
    }

    #[test]
    fn tenor_landing_releases_pressure_before_the_next_accent() {
        for fs in [44100., 48000., 96000.] {
            let mut bell = BellCarry::for_instrument(fs, "tenor_sax");
            let mut l = vec![0.05; (0.15 * fs) as usize];
            let mut r = l.clone();
            bell.run(&mut l, &mut r);
            bell.change(true);
            l.fill(0.2);
            r.fill(0.2);
            bell.run(&mut l, &mut r);
            assert!(l[(0.02 * fs) as usize] < 0.17);
            assert!(l[l.len()-1] > 0.19);
        }
    }

    #[test]
    fn bell_carry_only_smooths_connected_landings() {
        for rate in [44100., 48000., 96000.] {
            let mut bell = BellCarry::new(rate);
            let n = (0.1 * rate) as usize;
            let mut l = vec![0.1; n];
            let mut r = vec![0.05; n];
            bell.run(&mut l, &mut r);
            assert!(l.iter().all(|&x| x == 0.1));
            bell.change(true);
            l.fill(0.3);
            r.fill(0.15);
            bell.run(&mut l, &mut r);
            assert!(l[n/3] > 0.15 && l[n/3] < 0.23);
            assert!(l.iter().zip(&r).all(|(a,b)| *a == 2.0 * b));
            bell.change(false);
            l.fill(0.3);
            bell.run(&mut l, &mut r);
            assert!((l[n-1] - 0.3).abs() < 0.0001);
        }
    }

    #[test]
    fn retarget_keeps_the_audible_filter_during_a_slur() {
        let mut c = Comb::new(48000.);
        c.retarget(&[2.; HARMONICS], 440., 48000.);
        c.retarget(&[-6.; HARMONICS], 493., 48000.);
        c.mix = 0.37;
        let blend: Vec<_> = c.old.iter().zip(&c.now).map(|(a,b)| a+(b-a)*c.mix).collect();
        c.retarget(&[4.; HARMONICS], 523., 48000.);
        assert_eq!(c.old, blend);
    }

    #[test]
    fn response_interpolates_in_pitch_and_pressure() {
        let rows = [(40, 20, [-16]), (40, 80, [16]), (52, 60, [32])];
        assert_eq!(interpolate(&rows, 40., 50.), [0.]);
        assert_eq!(interpolate(&rows, 46., 50.), [1.]);
        assert_eq!(interpolate(&rows, 52., 127.), [2.]);
        assert_eq!(interpolate(&rows, 56., 0.), [1.]);
        assert_eq!(interpolate::<1>(&[], 60., 127.), [0.]);
    }

    #[test]
    fn calibration_knots_are_ordered_and_bounded() {
        fn check<const N: usize>(rows: &[(u8, u8, [i8; N])], limit: i8) {
            assert!(rows.windows(2).all(|r| (r[0].0, r[0].1) < (r[1].0, r[1].1)));
            for (_, _, gains) in rows {
                assert!(gains.iter().all(|g| g.unsigned_abs() <= limit as u8));
            }
        }
        for v in tables::VOICINGS.iter().chain(BODY_ONLY) {
            check(body_radiation::curve(v.id), 64);
            check(partial_balance::curve(v.id), 104);
        }
    }

    #[test]
    fn dry_room_prevents_double_spatialization() {
        let fs = 48_000.0;
        let lr_corr = |l: &[f32], r: &[f32]| -> f64 {
            let (mut dot, mut el, mut er) = (0.0, 0.0, 0.0);
            for (&a, &b) in l.iter().zip(r.iter()) {
                let (a, b) = (a as f64, b as f64);
                dot += a * b;
                el += a * a;
                er += b * b;
            }
            dot / (el * er).sqrt().max(1e-12)
        };

        // the catalog's trombones now voice through voicing_classic; this stage keeps its own engine
        use crate::trumpet::{BrassKind, TrumpetSynth};
        for (id, kind) in [
            ("alto_trombone", BrassKind::AltoTrombone),
            ("tenor_trombone", BrassKind::TenorTrombone),
            ("bass_trombone", BrassKind::BassTrombone),
        ] {
            let engine = || Box::new(TrumpetSynth::new(kind, fs, 7));
            let mut v = Voiced::wrap(engine(), table(id).unwrap(), fs, 7);

            // Check smooth spatial_scale gating across room = 0.0, 0.01, 0.03, 0.06
            v.set_control("room", 0.0);
            assert_eq!(v.spatial_scale(), 0.0, "{id} room=0.0 should gate spatialization to 0");
            v.set_control("room", 0.01);
            assert_eq!(v.spatial_scale(), 0.0, "{id} room=0.01 should gate spatialization to 0");
            v.set_control("room", 0.03);
            let mid = v.spatial_scale();
            assert!(mid > 0.2 && mid < 0.8, "{id} room=0.03 should smoothly ramp, got {mid}");
            v.set_control("room", 0.06);
            assert_eq!(v.spatial_scale(), 1.0, "{id} room=0.06 should be full stereo");

            // Render dry spot-mic (room=0.0): lr_corr must stay near 1.0
            v.set_control("room", 0.0);
            v.note_on(64, 96);
            let mut l = vec![0.0_f32; 16_384];
            let mut r = vec![0.0_f32; 16_384];
            v.render(&mut l, &mut r);
            let corr_dry = lr_corr(&l, &r);
            assert!(
                corr_dry > 0.99,
                "{id} dry room=0.0 expected lr_corr > 0.99, got {corr_dry:.5}"
            );

            // Render with room=0.35: full stereo ambience active
            let mut wet = Voiced::wrap(engine(), table(id).unwrap(), fs, 7);
            wet.set_control("room", 0.35);
            wet.note_on(64, 96);
            let mut wl = vec![0.0_f32; 16_384];
            let mut wr = vec![0.0_f32; 16_384];
            wet.render(&mut wl, &mut wr);
            let corr_wet = lr_corr(&wl, &wr);
            assert!(
                corr_wet < 0.985,
                "{id} wet room=0.35 expected stereo decorrelation (lr_corr < 0.985), got {corr_wet:.5}"
            );
        }
    }

    #[test]
    fn voiced_space_floor_is_zero_when_dry_and_bounded_outdoors() {
        let fs = 48_000.0;
        let def = crate::suite::InstrumentDef::find("bb_trumpet").unwrap();

        // 1. Dry / studio room (<= 0.55) with zero note input -> space_floor stays strictly 0.0
        for &room in &[0.0, 0.25, 0.55] {
            let mut v = Voiced::wrap(def.engine(fs, 7), table("bb_trumpet").unwrap(), fs, 7);
            v.set_control("room", room);
            let mut l = vec![0.0_f32; 4096];
            let mut r = vec![0.0_f32; 4096];
            v.render(&mut l, &mut r);
            assert_eq!(
                v.space_floor.level(),
                0.0,
                "expected space_floor.level() == 0.0 at room={room}"
            );
            assert_eq!(
                v.space_floor.tick_stereo(),
                (0.0, 0.0),
                "expected exact zero space_floor tick at room={room}"
            );
        }

        // 2. Outdoor room (0.72) -> smooth bounded air bed strictly < -46 dBFS RMS
        let mut out_v = Voiced::wrap(def.engine(fs, 7), table("bb_trumpet").unwrap(), fs, 7);
        out_v.set_control("room", 0.72);
        let mut warm_l = vec![0.0_f32; 9600];
        let mut warm_r = vec![0.0_f32; 9600];
        out_v.render(&mut warm_l, &mut warm_r);
        let mut l = vec![0.0_f32; 24_000];
        let mut r = vec![0.0_f32; 24_000];
        out_v.render(&mut l, &mut r);
        let sq_l: f64 = l.iter().map(|&x| (x as f64) * (x as f64)).sum();
        let sq_r: f64 = r.iter().map(|&x| (x as f64) * (x as f64)).sum();
        let dbfs_l = 10.0 * (sq_l / l.len() as f64).max(1e-18).log10();
        let dbfs_r = 10.0 * (sq_r / r.len() as f64).max(1e-18).log10();
        assert!(
            dbfs_l < -46.0 && dbfs_r < -46.0,
            "outdoor Voiced space_floor exceeded -46 dBFS: L={dbfs_l:.2}, R={dbfs_r:.2}"
        );
        assert!(
            dbfs_l > -68.0 && dbfs_r > -68.0,
            "outdoor Voiced space_floor unexpectedly silent at room=0.72: L={dbfs_l:.2}, R={dbfs_r:.2}"
        );
    }
}
