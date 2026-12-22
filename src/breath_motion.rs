//! Slow breath motion shared by the reeds and the brass (moved out of reed.rs so either
//! reed engine can be used).

use crate::dsp::Rng;

/// Slow, nonperiodic corrections by the player's jaw and diaphragm. Each
/// target has a bounded excursion. Interpolate with zero endpoint velocity
/// so that no discontinuity reaches the bore, even at a legato transition.
pub struct BreathMotion {
    rng: Rng,
    phase: f64,
    step: f64,
    from: [f64; 2],
    to: [f64; 2],
    depth: f64,
    slew: f64,
}

impl BreathMotion {
    pub fn new(seed: u64, fs: f64) -> Self {
        Self {
            rng: Rng::new(seed ^ 0x4352_414e_4552_4545),
            phase: 1.0,
            step: 0.0,
            from: [0.0; 2],
            to: [0.0; 2],
            depth: 0.0,
            slew: 1.0 - (-1.0 / (0.020 * fs)).exp(),
        }
    }

    #[inline]
    pub fn tick(&mut self, fs: f64, depth: f64) -> (f64, f64) {
        if self.phase >= 1.0 {
            self.phase -= 1.0;
            self.from = self.to;
            self.to = [self.rng.next_bipolar(), self.rng.next_bipolar()];
            self.step = (8.0 + 8.0 * self.rng.next_unipolar()) / fs;
        }
        self.depth += self.slew * (depth - self.depth);
        let a = smoothstep(self.phase);
        self.phase += self.step;
        let at = |i: usize| (self.from[i] + (self.to[i] - self.from[i]) * a) * self.depth;
        (at(0), at(1))
    }
}


#[inline]
fn smoothstep(x: f64) -> f64 {
    let t = x.clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}
