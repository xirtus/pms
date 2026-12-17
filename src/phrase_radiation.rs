//! Residual body and bell response, following pitch and playing strength.
//! Fixed poles keep fast expression changes stable. Only gains move.
//! The shared microphone hears the entire chord, so back off on overlaps.
#[path = "phrase_curves.rs"]
mod data;
use data::{Curve, CENTERS, Q};
const BANDS: usize = CENTERS.len();

#[derive(Default, Clone, Copy)]
struct Section {
    b: f64,
    a1: f64,
    a2: f64,
    z: [[f64; 2]; 2],
    gain: f64,
    target: f64,
}

pub(super) struct Response {
    rows: &'static [Curve],
    bank: [Section; BANDS],
    trim: f64,
    goal: f64,
    speed: f64,
    first: bool,
}

fn curve(rows: &[Curve], mode: u8, note: f64, vel: f64) -> [f64; BANDS + 1] {
    let group = &rows[rows.partition_point(|x| x.0 < mode)..rows.partition_point(|x| x.0 <= mode)];
    if group.is_empty() {
        return [0.; BANDS + 1];
    }
    let at = group.partition_point(|x| (x.1 as f64) < note);
    let a = group[at.saturating_sub(1)].1;
    let b = group[at.min(group.len() - 1)].1;
    let level = |n: u8| -> [f64; BANDS + 1] {
        let row = &group[group.partition_point(|x| x.1 < n)..group.partition_point(|x| x.1 <= n)];
        let k = row.partition_point(|x| (x.2 as f64) < vel);
        let l = &row[k.saturating_sub(1)];
        let h = &row[k.min(row.len() - 1)];
        let t = if h.2 > l.2 {
            (vel - l.2 as f64) / (h.2 - l.2) as f64
        } else {
            0.
        };
        std::array::from_fn(|i| ((1. - t) * l.3[i] as f64 + t * h.3[i] as f64) / 16.)
    };
    let t = if b > a {
        (note - a as f64) / (b - a) as f64
    } else {
        0.
    };
    let distance = (note - a as f64).abs().min((note - b as f64).abs());
    let weight = 1. / (1. + (distance / 3.).powi(2));
    let (lo, hi) = (level(a), level(b));
    std::array::from_fn(|i| weight * ((1. - t) * lo[i] + t * hi[i]))
}

impl Response {
    pub(super) fn new(id: &str, fs: f64) -> Self {
        let rows = data::rows(id);
        let bank = CENTERS.map(|f| {
            if rows.is_empty() || f >= 0.45 * fs {
                return Section::default();
            }
            let w = std::f64::consts::TAU * f / fs;
            let a = w.sin() / (2. * Q);
            Section {
                b: a / (1. + a),
                a1: -2. * w.cos() / (1. + a),
                a2: (1. - a) / (1. + a),
                ..Section::default()
            }
        });
        Self {
            rows,
            bank,
            trim: 1.,
            goal: 1.,
            speed: 1. - (-1. / (0.006 * fs)).exp(),
            first: true,
        }
    }
    pub(super) fn aim(&mut self, note: f64, pressure: f64, mode: u8, held: i32) {
        if self.rows.is_empty() || held == 0 {
            return;
        }
        let db = curve(self.rows, mode, note, pressure);
        let amount = if held > 1 { 0. } else { 1. };
        for (s, x) in self.bank.iter_mut().zip(db) {
            s.target = 10f64.powf(amount * x / 20.) - 1.;
            if self.first {
                s.gain = s.target;
            }
        }
        self.goal = 10f64.powf(amount * db[BANDS] / 20.);
        if self.first {
            self.trim = self.goal;
        }
        self.first = false;
    }
    pub(super) fn clear(&mut self) {
        self.first = true;
        for s in &mut self.bank {
            s.z = [[0.; 2]; 2];
        }
    }
    pub(super) fn render(&mut self, l: &mut [f32], r: &mut [f32]) {
        if self.first {
            return;
        }
        let speed = self.speed;
        for s in &mut self.bank {
            if s.b == 0. || (s.target == 0. && s.gain.abs() < 1e-8) {
                s.z = [[0.; 2]; 2];
                s.gain = 0.;
                continue;
            }
            let mut gain = s.gain;
            for (z, samples) in s.z.iter_mut().zip([&mut *l, &mut *r]) {
                let [mut z0, mut z1] = *z;
                gain = s.gain;
                for y in samples {
                    let x = *y as f64;
                    let v = s.b * x + z0;
                    z0 = z1 - s.a1 * v;
                    z1 = -s.b * x - s.a2 * v;
                    gain += speed * (s.target - gain);
                    *y = (x + gain * v) as f32;
                }
                *z = [z0 + 1e-24, z1];
            }
            s.gain = gain;
        }
        for (a, b) in l.iter_mut().zip(r) {
            self.trim += speed * (self.goal - self.trim);
            *a *= self.trim as f32;
            *b *= self.trim as f32;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn transfer_is_continuous_and_flat_on_chords() {
        let rows = data::rows("honky_tonk");
        let before = curve(rows, 0, 59.9999, 90.);
        let after = curve(rows, 0, 60.0001, 90.);
        assert!(before.iter().zip(after).all(|(a, b)| (a - b).abs() < 0.001));
        let mut stage = Response::new("honky_tonk", 48000.);
        stage.aim(60., 90., 0, 1);
        assert!(stage.bank.iter().any(|s| s.target.abs() > 0.1));
        stage.aim(67., 90., 0, 2);
        assert!(stage.bank.iter().all(|s| s.target == 0.));
        assert_eq!(stage.goal, 1.);
    }

    #[test]
    fn pressure_sweeps_stay_stable_and_reset() {
        for fs in [32000., 44100., 48000., 96000.] {
            let mut stage = Response::new("bb_trumpet", fs);
            let mut x = [0.0; 127];
            for k in 0..128 {
                stage.aim(53. + (k % 19) as f64, k as f64, 0, 1);
                x.fill(0.);
                x[0] = 0.2;
                let mut r = x;
                stage.render(&mut x, &mut r);
                assert!(x.iter().all(|v| v.is_finite() && v.abs() < 1.));
                assert_eq!(x, r);
            }
            stage.clear();
            stage.aim(60., 90., 0, 1);
            let mut l = [0.; 1024];
            let mut r = l;
            stage.render(&mut l, &mut r);
            assert!(l.iter().chain(&r).all(|v| v.abs() < 1e-18));
        }
    }
}
