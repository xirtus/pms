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
use crate::wear::Wear;
use std::f64::consts::{LN_10, PI, TAU};

#[path = "voicing_tables_classic.rs"]
mod tables;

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

/// The note a brass instrument's soft and loud clips were played on (see `shared`).
fn loud_soft_note(id: &str) -> Option<f64> {
    Some(match id {
        "bass_trombone" => 34.0,
        "contrabass_tuba" => 36.0,
        "bass_tuba" => 39.0,
        "tenor_trombone" | "tenor_bass_trombone" | "double_bass_trombone" | "euphonium" => 46.0,
        "alto_trombone" => 51.0,
        "french_horn_f" => 53.0,
        "french_horn_bb" => 58.0,
        "eb_flugelhorn" => 70.0,
        _ => return None,
    })
}

/// What loud or soft playing does to harmonic `k` of `note`, from a table measured on note `at`.
/// Up to a semitone away it is the table. Its peaks and dips belong to that one note, though: put on
/// another, a single harmonic swells out of the chord by 10 dB as the player leans in. So by a
/// fourth away only the trend is left, read at the same frequency.
fn shared(t: &[f32; HARMONICS], note: f64, at: f64, k: usize) -> f32 {
    let near = (1.0 - ((note - at).abs() - 1.0) / 4.0).clamp(0.0, 1.0) as f32;
    if near == 1.0 {
        return t[k];
    }
    let h = (k + 1) as f64 * 2f64.powf((note - at) / 12.0) - 1.0;
    let (mut sum, mut weight) = (0.0, 0.0);
    for (j, v) in t.iter().enumerate() {
        let w = (-((j as f64 - h.min(HARMONICS as f64 - 1.0)) / 2.5).powi(2)).exp() as f32;
        sum += w * v;
        weight += w;
    }
    near * t[k] + (1.0 - near) * sum / weight.max(1e-6)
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
        let (soft, loud) = match loud_soft_note(self.id) {
            Some(at) => (shared(&self.harm_soft, note, at, k), shared(&self.harm_loud, note, at, k)),
            None => (self.harm_soft[k], self.harm_loud[k]),
        };
        (between(self.harm, note, k) + self.dynamic(expr, soft, loud)).clamp(-18.0, 15.0)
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

/// Radix-2 FFT, in place. `turn` holds cos and sin of the first half turn in n / 2 steps.
fn fft(re: &mut [f64], im: &mut [f64], turn: &[(f64, f64)], inverse: bool) {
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
    let sign = if inverse { 1.0 } else { -1.0 };
    let mut len = 2;
    while len <= n {
        let half = len / 2;
        for (re, im) in re.chunks_exact_mut(len).zip(im.chunks_exact_mut(len)) {
            let ((r0, r1), (i0, i1)) = (re.split_at_mut(half), im.split_at_mut(half));
            for k in 0..half {
                let (c, s) = turn[k * (n / len)];
                let s = s * sign;
                let (x, y) = (r1[k] * c - i1[k] * s, r1[k] * s + i1[k] * c);
                (r1[k], i1[k]) = (r0[k] - x, i0[k] - y);
                r0[k] += x;
                i0[k] += y;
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

/// Workspace of one filter design. Each of its three stages is one FFT, so that a design made while
/// a note sounds can be spread over several steps.
struct Design {
    re: Vec<f64>,
    im: Vec<f64>,
    turn: Vec<(f64, f64)>,
}

impl Design {
    fn new() -> Self {
        let turn = (0..NFFT / 2).map(|k| (TAU * k as f64 / NFFT as f64).cos()).zip((0..NFFT / 2).map(|k| (TAU * k as f64 / NFFT as f64).sin())).collect();
        Self { re: vec![0.0; NFFT], im: vec![0.0; NFFT], turn }
    }

    /// Minimum-phase filter with the given levels (dB) at multiples of f0, flat below the first; time-reversed.
    fn stage(&mut self, stage: usize, db: &[f64; HARMONICS], f0: f64, fs: f64, out: &mut [f32]) {
        let (re, im, turn) = (&mut self.re[..], &mut self.im[..], &self.turn[..]);
        match stage {
            0 => {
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
                fft(re, im, turn, true);
            }
            1 => {
                for i in 1..NFFT / 2 {
                    re[i] *= 2.0;
                    re[NFFT - i] = 0.0;
                }
                im.fill(0.0);
                fft(re, im, turn, false);
            }
            _ => {
                for (r, i) in re.iter_mut().zip(im.iter_mut()) {
                    let m = r.exp();
                    (*r, *i) = (m * i.cos(), m * i.sin());
                }
                fft(re, im, turn, true);
                let from = TAPS * 3 / 4;
                for (i, y) in out.iter_mut().rev().enumerate() {
                    *y = (re[i] * if i < from { 1.0 } else { 0.5 + 0.5 * (PI * (i - from) as f64 / (TAPS / 4) as f64).cos() }) as f32;
                }
            }
        }
    }
}

/// How far one overtone's level drifts by itself while a note is held, dB, and how fast, Hz. In the
/// refs every overtone does, each on its own and mostly differently left and right: the player and
/// the room are never still. Overtones that stand in fixed proportion sound like a machine.
const LIVE_DB: f64 = 1.3;
const LIVE_HZ: f64 = 2.0;
/// Share of that drift both ears hear alike.
const LIVE_BOTH: f64 = 0.5;
/// Time one set of levels takes to turn into the next, s.
const LIVE_S: f64 = 0.05;

/// Brass whose overtones drift. The trumpets, trombones and contrabass tuba are left out: Andreas
/// approved them as they were before the drift.
fn drifts(id: &str) -> bool {
    matches!(id, "bb_flugelhorn" | "eb_flugelhorn" | "french_horn_f" | "french_horn_bb" | "euphonium" | "bass_tuba")
}

/// Slow drift of every harmonic, left and right.
struct Live {
    w: [[[f64; 2]; HARMONICS]; 3],
    db: [[f64; HARMONICS]; 2],
    next: [Vec<f32>; 2],
    design: Design,
    stage: usize,
    rng: u64,
}

impl Live {
    fn new(seed: u64) -> Self {
        let mut live = Self {
            w: [[[0.0; 2]; HARMONICS]; 3],
            db: [[0.0; HARMONICS]; 2],
            next: [vec![0.0; TAPS], vec![0.0; TAPS]],
            design: Design::new(),
            stage: 0,
            rng: seed.wrapping_mul(0xD134_2543_DE82_EF95) | 1,
        };
        (0..40).for_each(|_| live.drift());
        live
    }

    fn drift(&mut self) {
        let p = (-TAU * LIVE_HZ * LIVE_S).exp();
        let norm = ((1.0 - p * p).powi(3) / (1.0 + p * p)).sqrt() / (1.0 - p).powi(2);
        for w in self.w.iter_mut().flatten() {
            let mut z = self.rng;
            z ^= z << 13;
            z ^= z >> 7;
            z ^= z << 17;
            self.rng = z;
            let x = ((z >> 11) as f64 / (1u64 << 53) as f64 - 0.5) * 12f64.sqrt();
            w[0] = p * w[0] + (1.0 - p) * x;
            w[1] = p * w[1] + (1.0 - p) * w[0];
        }
        for c in 0..2 {
            for k in 0..HARMONICS {
                let x = LIVE_BOTH.sqrt() * self.w[2][k][1] + (1.0 - LIVE_BOTH).sqrt() * self.w[c][k][1];
                // the upper ones move more: the same step of the player is more of their wavelength
                let more = 1.0 + 0.5 * (k as f64 / 6.0).min(1.0);
                self.db[c][k] = LIVE_DB * more * (x * norm).clamp(-2.5, 2.5);
            }
        }
    }
}

/// The harmonic filter in use and the one fading out.
struct Comb {
    now: [Vec<f32>; 2],
    old: [Vec<f32>; 2],
    mix: f32,
    step: f32,
    hist: [Vec<f32>; 2],
    at: usize,
}

impl Comb {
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
        for (x, y) in l.iter_mut().zip(r.iter_mut()) {
            // the history is written twice, so a filter always sees one straight run of samples
            for (h, v) in self.hist.iter_mut().zip([*x, *y]) {
                h[self.at] = v;
                h[self.at + TAPS] = v;
            }
            let s = self.at + 1;
            let (a, b) = (&self.hist[0][s..s + TAPS], &self.hist[1][s..s + TAPS]);
            (*x, *y) = (Self::dot(&self.now[0], a), Self::dot(&self.now[1], b));
            if self.mix < 1.0 {
                let (p, q) = (Self::dot(&self.old[0], a), Self::dot(&self.old[1], b));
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
    to: [[f64; 4]; 2],
    pole: f64,
    norm: f64,
    rng: u64,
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
            to: base,
            pole: 0.0,
            norm: 1.0,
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
                self.to[c][j] = to.max(2.0);
                self.dd[c][j] = (self.to[c][j] - self.d[c][j]) / STEP as f64;
            }
        }
    }

    fn run(&mut self, l: &mut [f32], r: &mut [f32], spatial: f32) {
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
            if self.level > 0.0 {
                for c in 0..2 {
                    self.line[c][self.at] = v[c];
                    let mut e = 0.0;
                    for j in 0..4 {
                        let d = self.d[c][j];
                        // stop at the target: a host block can be far longer than one drift step
                        let (dd, to) = (self.dd[c][j], self.to[c][j]);
                        self.d[c][j] = if dd >= 0.0 { (d + dd).min(to) } else { (d + dd).max(to) };
                        let i = d as usize;
                        let f = (d - i as f64) as f32;
                        let (a, b) = (self.line[c][(self.at + LINE - i) & (LINE - 1)], self.line[c][(self.at + LINE - i - 1) & (LINE - 1)]);
                        e += SIGN[c][j] * (a + (b - a) * f);
                    }
                    v[c] += spatial * self.level * e;
                }
                self.at = (self.at + 1) & (LINE - 1);
            }
            (*x, *y) = (v[0], v[1]);
        }
    }
}

/// Any engine, heard through its voicing.
pub struct Voiced {
    v: &'static Voicing,
    inner: Box<dyn PmsInstrument>,
    fs: f64,
    /// Section gains per dB of wanted curve (the regions overlap).
    solve: [[f64; REGIONS]; REGIONS],
    r: Vec<Region>,
    comb: Option<Comb>,
    live: Option<Box<Live>>,
    /// Levels of the harmonic filter in use, before their drift.
    harm_db: [f64; HARMONICS],
    /// How far the drift is let in: not at all on a dry spot mic.
    spatial: f32,
    air: Air,
    note: f64,
    expr: f64,
    /// Dynamic the current harmonic filter was made for.
    fitted: f64,
    held: i32,
    /// Seconds since the last tongued (not slurred) note.
    since: f64,
    /// Seconds since the last key was let go; negative while one is held.
    let_go: f64,
    gain: f32,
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
        let mut s = Self { v, inner, fs, solve: inv, r, comb: None, live: drifts(v.id).then(|| Box::new(Live::new(seed))), harm_db: [0.0; HARMONICS], spatial: 1.0, air: Air::new(v, fs, seed), note: 60.0, expr, fitted: expr, held: 0, since: 1.0, let_go: 9.0, gain: 1.0, left: 0 };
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
        let want: [f64; REGIONS] = std::array::from_fn(|k| if k < n { self.v.region(self.note, self.expr, k) } else { 0.0 });
        for (s, row) in self.r.iter_mut().zip(&self.solve) {
            s.goal = row.iter().zip(&want).map(|(a, b)| a * b).sum::<f64>().clamp(-20.0, 20.0);
        }
    }

    /// Fade to the harmonic filter of the current note.
    fn refit(&mut self) {
        if self.v.harm.is_empty() {
            return;
        }
        self.fitted = self.expr;
        self.harm_db = std::array::from_fn(|k| self.v.harmonic(self.note, self.expr, k));
        let f0 = self.hz();
        let mut design = Design::new();
        let mut h = [vec![0.0; TAPS], vec![0.0; TAPS]];
        for (c, h) in h.iter_mut().enumerate() {
            let db = self.drifted(c);
            (0..3).for_each(|stage| design.stage(stage, &db, f0, self.fs, h));
        }
        if let Some(l) = &mut self.live {
            l.stage = 0;
        }
        let step = (1.0 / (0.02 * self.fs)) as f32;
        match &mut self.comb {
            Some(c) => {
                // caught in mid-fade, the new fade starts from what is sounding now
                for (o, n) in c.old.iter_mut().flatten().zip(c.now.iter().flatten()) {
                    *o += (n - *o) * c.mix;
                }
                c.now = h;
                c.mix = 0.0;
                c.step = step;
            }
            None => {
                let hist = [vec![0.0; 2 * TAPS], vec![0.0; 2 * TAPS]];
                self.comb = Some(Comb { old: h.clone(), now: h, mix: 1.0, step, hist, at: 0 });
            }
        }
    }

    fn hz(&self) -> f64 {
        440.0 * 2f64.powf((self.note - 69.0) / 12.0)
    }

    fn drifted(&self, c: usize) -> [f64; HARMONICS] {
        std::array::from_fn(|k| self.harm_db[k] + self.live.as_ref().map_or(0.0, |l| self.spatial as f64 * l.db[c][k]))
    }

    /// One step of the overtones' own drift: six for the next pair of filters, then wait for the
    /// fade to the last pair to end.
    fn live(&mut self) {
        let f0 = self.hz();
        let stage = self.live.as_ref().map_or(0, |l| l.stage);
        let db = self.drifted(stage / 3 % 2);
        let (Some(l), Some(c)) = (&mut self.live, &mut self.comb) else { return };
        if stage < 6 {
            l.design.stage(stage % 3, &db, f0, self.fs, &mut l.next[stage / 3]);
            l.stage += 1;
        } else if c.mix >= 1.0 {
            std::mem::swap(&mut c.old, &mut c.now);
            std::mem::swap(&mut c.now, &mut l.next);
            c.mix = 0.0;
            c.step = (1.0 / (LIVE_S * self.fs)) as f32;
            l.drift();
            l.stage = 0;
        }
    }

    fn lift(&mut self) {
        self.held = (self.held - 1).max(0);
        if self.held == 0 && self.let_go < 0.0 {
            self.let_go = 0.0;
        }
    }

    /// The dynamic moved: new region gains, and a new filter once it is worth one and the last fade is done.
    fn swell(&mut self, expr: f64) {
        self.expr = expr;
        self.aim();
        if self.live.is_some() {
            // the next drift step takes it along
            self.harm_db = std::array::from_fn(|k| self.v.harmonic(self.note, self.expr, k));
        } else if (self.expr - self.fitted).abs() > 6.0 && self.comb.as_ref().is_some_and(|c| c.mix >= 1.0) {
            self.refit();
        }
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
        if self.air.level > 0.0 {
            self.air.drift();
        }
        if self.let_go < 4.0 {
            self.live();
        }
    }
}

impl PmsInstrument for Voiced {
    fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity > 0 {
            if self.held == 0 {
                self.since = 0.0;
            }
            self.held += 1;
            self.let_go = -1.0;
            self.note = note as f64;
            self.aim();
            self.refit();
        }
        self.inner.note_on(note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        self.lift();
        self.inner.note_off(note);
    }
    fn note_off_velocity(&mut self, note: u8, velocity: u8) {
        self.lift();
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
        for s in &mut self.r {
            s.z = [[0.0; 2]; 2];
        }
        self.held = 0;
        self.let_go = 9.0;
        if let Some(c) = &mut self.comb {
            c.hist.iter_mut().for_each(|h| h.fill(0.0));
        }
        self.air.line.iter_mut().chain(self.air.ap.iter_mut().flatten()).for_each(|h| h.fill(0.0));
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
        // a dry spot mic (room at 0) gets no moving reflections: they would decorrelate
        // left and right, and a host adding its own room would spatialize twice
        let spatial = match self.inner.get_control("room").or_else(|| self.inner.get_control("ambience")) {
            Some(room) if room <= 0.01 => 0.0,
            Some(room) if room < 0.05 => {
                let t = ((room - 0.01) / 0.04) as f32;
                t * t * (3.0 - 2.0 * t)
            }
            _ => 1.0,
        };
        self.spatial = spatial;
        self.air.run(&mut out_l[..len], &mut out_r[..len], spatial);
        if self.v.stop.iter().any(|&x| x != 0.0) {
            let t = self.let_go;
            let db = if t < 0.0 || t >= STOPS[7] + 0.1 {
                0.0
            } else if t >= STOPS[7] {
                self.v.stop[7] as f64 * (1.0 - (t - STOPS[7]) / 0.1)
            } else {
                let k = STOPS.iter().rposition(|&s| s <= t).unwrap_or(0);
                let x = (t - STOPS[k]) / (STOPS[k + 1] - STOPS[k]);
                self.v.stop[k] as f64 * (1.0 - x) + self.v.stop[k + 1] as f64 * x
            };
            let (to, q) = (10f64.powf(db / 20.0) as f32, (1.0 / (0.002 * self.fs)) as f32);
            for (x, y) in out_l[..len].iter_mut().zip(out_r[..len].iter_mut()) {
                self.gain += (to - self.gain) * q;
                *x *= self.gain;
                *y *= self.gain;
            }
        }
        for y in out_l.iter_mut().chain(out_r.iter_mut()) {
            let a = y.abs();
            if a > 0.85 {
                *y = y.signum() * (0.85 + 0.14 * ((a - 0.85) / 0.14).tanh());
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    /// Leaning into a note must not pull one harmonic out of the chord.
    #[test]
    fn loud_playing_lifts_the_harmonics_together() {
        for id in ["bass_trombone", "tenor_trombone", "alto_trombone", "euphonium", "french_horn_f", "french_horn_bb", "bass_tuba", "eb_flugelhorn"] {
            let v = table(id).unwrap();
            let at = loud_soft_note(id).unwrap();
            assert_eq!(shared(&v.harm_loud, at, at, 5), v.harm_loud[5]);
            let spikes = |g: &[f32; HARMONICS]| g.windows(2).map(|w| (w[1] - w[0]).abs()).fold(0.0f32, f32::max);
            for step in [-12.0, -7.0, 5.0, 7.0, 12.0] {
                let g: [f32; HARMONICS] = std::array::from_fn(|k| shared(&v.harm_loud, at + step, at, k));
                let (here, there) = (spikes(&g), spikes(&v.harm_loud));
                assert!(here < 0.5 * there, "{id} {step:+}: neighbours {here:.1} dB apart, {there:.1} on the measured note");
            }
        }
    }
}
