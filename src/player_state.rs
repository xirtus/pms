//! Virtual player state modeling physical human expression nuances:
//! bow-arm position/reversal coast, lung tank depletion/refill, delayed 1/f vibrato bloom,
//! micro-intonation onset settle/release sag/interval gravity, and directional player sway.
//!
//! Real-time safe (zero heap allocations, no panics), deterministic per seed, zero external deps.

use std::f64::consts::TAU;

use crate::dsp::{PinkNoise, Rng};

#[inline]
fn sanitize(x: f64, fallback: f64) -> f64 {
    if x.is_finite() {
        x
    } else {
        fallback
    }
}

#[inline]
fn clamp_unit(x: f64) -> f64 {
    sanitize(x, 0.0).clamp(0.0, 1.0)
}

/// Controls how autonomous virtual-player phrasing interacts with live MIDI CCs.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum ExpressionMode {
    /// Autonomous virtual player only; live CC overrides are ignored.
    Auto,
    /// Virtual player phrasing blended with live CC overrides (default).
    #[default]
    Hybrid,
    /// Autonomous virtual player phrasing disabled; only explicit CC values apply.
    Manual,
}

/// Bow-arm kinematics: position along the hair `[0.0, 1.0]` (frog to tip),
/// stroke direction (`+1.0` down-bow, `-1.0` up-bow), and zero-crossing coast timer.
#[derive(Debug, Clone)]
pub struct BowArmState {
    /// Normalized bow position: `0.0` = frog, `1.0` = tip.
    pub pos: f64,
    /// Stroke direction: `+1.0` = down-bow, `-1.0` = up-bow.
    pub dir: f64,
    /// Remaining zero-crossing coast time in seconds (`0.010..=0.025` on reversal).
    pub coast_timer: f64,
    coast_duration: f64,
}

impl Default for BowArmState {
    fn default() -> Self {
        Self::new()
    }
}

impl BowArmState {
    /// Creates a new `BowArmState` starting near the lower-middle bow on a down-bow.
    pub fn new() -> Self {
        Self {
            pos: 0.25,
            dir: 1.0,
            coast_timer: 0.0,
            coast_duration: 0.018,
        }
    }

    /// Returns frog-weight factor in `[0.45, 1.0]`: heavier/grittier near frog (`0.0`),
    /// lighter/airier near tip (`1.0`).
    #[inline]
    pub fn frog_weight(&self) -> f64 {
        let p = clamp_unit(self.pos);
        0.45 + 0.55 * (1.0 - p).powf(1.25)
    }

    /// Returns smooth velocity/force attenuation `[0.0, 1.0]` during zero-crossing coast.
    #[inline]
    pub fn coast_gain(&self) -> f64 {
        if self.coast_timer <= 0.0 || self.coast_duration <= 0.0 {
            1.0
        } else {
            let t = (self.coast_timer / self.coast_duration).clamp(0.0, 1.0);
            // Smooth dip at zero crossing: 1.0 -> 0.15 -> 1.0
            let arch = (std::f64::consts::PI * t).sin();
            1.0 - 0.85 * arch
        }
    }

    /// Advances bow position over `dt` seconds at `bow_speed` (normalized lengths/sec).
    /// Automatically reverses with a 10–25 ms zero-crossing coast when hitting `[0.04, 0.96]`.
    pub fn advance(&mut self, dt: f64, bow_speed: f64) {
        let dt = sanitize(dt, 0.0).max(0.0);
        let speed = sanitize(bow_speed, 0.0).abs();
        if dt <= 0.0 {
            return;
        }

        if self.coast_timer > 0.0 {
            self.coast_timer = (self.coast_timer - dt).max(0.0);
            return;
        }

        self.pos += self.dir * speed * dt;

        // Coast duration inversely scales with speed within [10 ms, 25 ms].
        let coast = (0.025 - 0.015 * (speed / 2.0).clamp(0.0, 1.0)).clamp(0.010, 0.025);

        if self.pos >= 0.96 && self.dir > 0.0 {
            self.pos = 0.96;
            self.dir = -1.0;
            self.coast_duration = coast;
            self.coast_timer = coast;
        } else if self.pos <= 0.04 && self.dir < 0.0 {
            self.pos = 0.04;
            self.dir = 1.0;
            self.coast_duration = coast;
            self.coast_timer = coast;
        } else {
            self.pos = self.pos.clamp(0.0, 1.0);
        }
    }

    /// Returns `true` while the bow is executing a zero-crossing reversal coast.
    #[inline]
    pub fn is_coasting(&self) -> bool {
        self.coast_timer > 0.0
    }

    /// Advances bow position over `dt` seconds with cross-voice staggered turnaround
    /// thresholds `(low_turn, high_turn)` and `speed_scale`.
    /// Exact bit-identical to [`Self::advance`] when `(low_turn, high_turn, speed_scale) == (0.04, 0.96, 1.0)`.
    pub fn advance_coupled(
        &mut self,
        dt: f64,
        bow_speed: f64,
        low_turn: f64,
        high_turn: f64,
        speed_scale: f64,
    ) {
        if low_turn == 0.04 && high_turn == 0.96 && speed_scale == 1.0 {
            self.advance(dt, bow_speed);
            return;
        }
        let dt = sanitize(dt, 0.0).max(0.0);
        let speed = sanitize(bow_speed, 0.0).abs() * sanitize(speed_scale, 1.0).clamp(0.4, 1.4);
        if dt <= 0.0 {
            return;
        }

        if self.coast_timer > 0.0 {
            self.coast_timer = (self.coast_timer - dt).max(0.0);
            return;
        }

        let lo = sanitize(low_turn, 0.04).clamp(0.005, 0.35);
        let hi = sanitize(high_turn, 0.96).clamp(0.65, 0.995);

        self.pos += self.dir * speed * dt;

        // Coast duration inversely scales with speed within [10 ms, 25 ms].
        let coast = (0.025 - 0.015 * (speed / 2.0).clamp(0.0, 1.0)).clamp(0.010, 0.025);

        if self.pos >= hi && self.dir > 0.0 {
            self.pos = self.pos.min(0.995);
            self.dir = -1.0;
            self.coast_duration = coast;
            self.coast_timer = coast;
        } else if self.pos <= lo && self.dir < 0.0 {
            self.pos = self.pos.max(0.005);
            self.dir = 1.0;
            self.coast_duration = coast;
            self.coast_timer = coast;
        } else {
            self.pos = self.pos.clamp(0.0, 1.0);
        }
    }

    /// Reverses bow direction on detached note attacks; legato (`detached == false`) continues.
    pub fn reverse_on_note(&mut self, detached: bool) {
        if detached {
            self.dir = if self.dir >= 0.0 { -1.0 } else { 1.0 };
            self.coast_duration = 0.016;
            self.coast_timer = 0.016;
        }
    }
}

/// Wind/brass lung capacity model with air depletion, 120 ms+ gap refill, and low-air pressure sag.
#[derive(Debug, Clone)]
pub struct LungTankState {
    /// Remaining air reserve in `[0.0, 1.0]`.
    pub air: f64,
    /// Remaining breath intake timer in seconds (`> 0.0` while inhaling).
    pub breath_intake: f64,
    gap_timer: f64,
}

impl Default for LungTankState {
    fn default() -> Self {
        Self::new()
    }
}

impl LungTankState {
    /// Creates a full lung tank.
    pub fn new() -> Self {
        Self {
            air: 1.0,
            breath_intake: 0.0,
            gap_timer: 0.0,
        }
    }

    /// Returns normalized pressure/pitch droop in `[0.0, 1.0]` when `air < 0.25`, else `0.0`.
    #[inline]
    pub fn pressure_sag(&self) -> f64 {
        let a = clamp_unit(self.air);
        if a >= 0.25 {
            0.0
        } else {
            let deficit = (0.25 - a) / 0.25;
            deficit * deficit
        }
    }

    /// Advances lung state over `dt` seconds.
    /// Depletes `air` while `sounding`, and refills during silent gaps `>= 120 ms`.
    pub fn step(&mut self, dt: f64, sounding: bool, pressure: f64) {
        let dt = sanitize(dt, 0.0).max(0.0);
        if dt <= 0.0 {
            return;
        }
        let p = clamp_unit(pressure);

        if sounding {
            self.gap_timer = 0.0;
            self.breath_intake = 0.0;
            let rate = 0.04 + 0.14 * p;
            self.air = (self.air - rate * dt).max(0.0);
        } else {
            self.gap_timer += dt;
            if self.gap_timer >= 0.120 {
                if self.breath_intake <= 0.0 && self.air < 0.999 {
                    self.breath_intake = 0.18 + 0.25 * (1.0 - self.air);
                }
                self.air = (self.air + 1.8 * dt).min(1.0);
                self.breath_intake = (self.breath_intake - dt).max(0.0);
            }
        }
    }

    /// Advances lung state over `dt` seconds with cross-voice breath depletion pacing.
    /// Exact bit-identical to [`Self::step`] when `depletion_scale == 1.0`.
    pub fn step_coupled(&mut self, dt: f64, sounding: bool, pressure: f64, depletion_scale: f64) {
        if depletion_scale == 1.0 {
            self.step(dt, sounding, pressure);
            return;
        }
        let dt = sanitize(dt, 0.0).max(0.0);
        if dt <= 0.0 {
            return;
        }
        let p = clamp_unit(pressure);
        let scale = sanitize(depletion_scale, 1.0).clamp(0.5, 1.4);

        if sounding {
            self.gap_timer = 0.0;
            self.breath_intake = 0.0;
            let rate = (0.04 + 0.14 * p) * scale;
            self.air = (self.air - rate * dt).max(0.0);
        } else {
            self.gap_timer += dt;
            if self.gap_timer >= 0.120 {
                if self.breath_intake <= 0.0 && self.air < 0.999 {
                    self.breath_intake = 0.18 + 0.25 * (1.0 - self.air);
                }
                self.air = (self.air + 1.8 * dt).min(1.0);
                self.breath_intake = (self.breath_intake - dt).max(0.0);
            }
        }
    }
}

/// Delayed vibrato onset with 1/f pink-noise rate and depth drift, plus optional
/// physical string-fingerboard `FingerRoll` position scaling (`Δf/f ∝ -ΔL/L`).
#[derive(Clone)]
pub struct VibratoBloom {
    note_elapsed: f64,
    onset_delay: f64,
    bloom_tau: f64,
    phase: f64,
    base_rate_hz: f64,
    base_depth_cents: f64,
    pink_rate: PinkNoise,
    pink_depth: PinkNoise,
    rng: Rng,
    /// Physical fingerboard-position excursion multiplier (`1.0` neutral default for non-strings
    /// and tests; rises gently high on the neck as vibrating length `L` shortens).
    finger_roll_scale: f64,
    /// True when the active note is an unstopped open string (cannot be finger-rolled on the nut).
    is_open_string: bool,
}

impl std::fmt::Debug for VibratoBloom {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("VibratoBloom")
            .field("note_elapsed", &self.note_elapsed)
            .field("onset_delay", &self.onset_delay)
            .field("base_rate_hz", &self.base_rate_hz)
            .field("base_depth_cents", &self.base_depth_cents)
            .finish()
    }
}

impl VibratoBloom {
    /// Creates a deterministic `VibratoBloom` from `seed`.
    pub fn new(seed: u64) -> Self {
        let mut rng = Rng::new(seed ^ 0x517C_C1B7_2722_0A95);
        let rate = 5.4 + 0.5 * rng.next_bipolar();
        Self {
            note_elapsed: 0.0,
            onset_delay: 0.300,
            bloom_tau: 0.160,
            phase: 0.0,
            base_rate_hz: rate,
            base_depth_cents: 24.0,
            pink_rate: PinkNoise::new(seed.wrapping_add(1)),
            pink_depth: PinkNoise::new(seed.wrapping_add(2)),
            rng,
            finger_roll_scale: 1.0,
            is_open_string: false,
        }
    }

    /// Configures physical string-fingerboard `FingerRoll` vibrato scaling (`Δf/f ∝ -ΔL/L`):
    /// - Open strings (`is_open_string == true`, e.g. violin `[55, 62, 69, 76]` or cello
    ///   `[36, 43, 50, 57]`) sit on the nut and suppress fingertip roll vibrato cleanly.
    /// - Stopped notes higher up the fingerboard have shorter vibrating length
    ///   `L / L0 = 2^(-semis/12)`, subtly widening vibrato depth (`1.0 .. 1.35`).
    pub fn set_finger_roll(&mut self, midi_note: u8, open_strings: [u8; 4], is_open_string: bool) {
        self.is_open_string = is_open_string;
        if is_open_string {
            self.finger_roll_scale = 0.0;
            return;
        }
        let open_m = open_strings
            .iter()
            .copied()
            .rev()
            .find(|&o| midi_note >= o)
            .unwrap_or(open_strings[0]);
        let semis = (midi_note as f64 - open_m as f64).max(0.0);
        // Sub-linear Δf/f ∝ (L0/L)^0.28 reflects human hand compensation in high positions.
        self.finger_roll_scale = 2f64.powf((semis / 12.0) * 0.28).clamp(0.95, 1.35);
    }

    /// Resets `FingerRoll` state back to neutral (`1.0`, not open string).
    #[inline]
    pub fn clear_finger_roll(&mut self) {
        self.finger_roll_scale = 1.0;
        self.is_open_string = false;
    }

    /// Returns the active `FingerRoll` position scale (`0.0` on open strings, `1.0` neutral default).
    #[inline]
    pub fn finger_roll_scale(&self) -> f64 {
        if self.is_open_string {
            0.0
        } else {
            self.finger_roll_scale
        }
    }

    /// Resets vibrato bloom for a new note with delayed onset in `[180 ms, 450 ms]`.
    pub fn note_on(&mut self, velocity: f64, style: f64) {
        let vel = clamp_unit(velocity);
        let sty = clamp_unit(style);
        let eagerness = 0.6 * vel + 0.4 * sty;
        let jitter = 0.02 * self.rng.next_bipolar();
        self.onset_delay = (0.450 - 0.270 * eagerness + jitter).clamp(0.180, 0.450);
        self.bloom_tau = 0.200 - 0.080 * eagerness;
        self.note_elapsed = 0.0;
        self.phase = 0.0;
    }

    /// Advances vibrato by `dt` seconds and returns `(cents_offset, centroid_mod)`.
    pub fn step(&mut self, dt: f64) -> (f64, f64) {
        let dt = sanitize(dt, 0.0).max(0.0);
        if dt <= 0.0 {
            return (0.0, 0.0);
        }

        self.note_elapsed += dt;
        if self.note_elapsed <= self.onset_delay {
            return (0.0, 0.0);
        }

        let active_t = self.note_elapsed - self.onset_delay;
        let env = 1.0 - (-active_t / self.bloom_tau.max(0.01)).exp();

        let rate_drift = 1.0 + 0.15 * self.pink_rate.next();
        let depth_drift = 1.0 + 0.30 * self.pink_depth.next();

        let rate = (self.base_rate_hz * rate_drift).clamp(3.8, 7.5);
        let mut depth = (self.base_depth_cents * depth_drift).clamp(8.0, 45.0);

        self.phase = (self.phase + rate * dt).rem_euclid(1.0);
        if self.is_open_string {
            return (0.0, 0.0);
        }
        if self.finger_roll_scale != 1.0 {
            depth = (depth * self.finger_roll_scale).clamp(0.0, 58.0);
        }
        let lfo = (TAU * self.phase).sin();

        let cents_offset = env * depth * lfo;
        let centroid_mod = env * (0.08 * lfo + 0.04 * env);
        (cents_offset, centroid_mod)
    }

    /// Returns the current vibrato oscillator phase in radians `[0, 2π)`.
    #[inline]
    pub fn phase_rad(&self) -> f64 {
        self.phase * TAU
    }

    /// Sets the vibrato oscillator phase in radians (wrapped to `[0, 2π)`).
    #[inline]
    pub fn set_phase_rad(&mut self, phase_rad: f64) {
        self.phase = (sanitize(phase_rad, 0.0) / TAU).rem_euclid(1.0);
    }

    /// Advances vibrato by `dt` seconds with an ensemble anti-locking `rate_nudge_hz`.
    /// Exact bit-identical to [`Self::step`] when `rate_nudge_hz == 0.0`.
    pub fn step_with_rate_nudge(&mut self, dt: f64, rate_nudge_hz: f64) -> (f64, f64) {
        if rate_nudge_hz == 0.0 {
            return self.step(dt);
        }
        let dt = sanitize(dt, 0.0).max(0.0);
        if dt <= 0.0 {
            return (0.0, 0.0);
        }

        self.note_elapsed += dt;
        if self.note_elapsed <= self.onset_delay {
            return (0.0, 0.0);
        }

        let active_t = self.note_elapsed - self.onset_delay;
        let env = 1.0 - (-active_t / self.bloom_tau.max(0.01)).exp();

        let rate_drift = 1.0 + 0.15 * self.pink_rate.next();
        let depth_drift = 1.0 + 0.30 * self.pink_depth.next();

        let nudge = sanitize(rate_nudge_hz, 0.0).clamp(-1.1, 1.1);
        let rate = (self.base_rate_hz * rate_drift + nudge).clamp(3.5, 7.8);
        let mut depth = (self.base_depth_cents * depth_drift).clamp(8.0, 45.0);

        self.phase = (self.phase + rate * dt).rem_euclid(1.0);
        if self.is_open_string {
            return (0.0, 0.0);
        }
        if self.finger_roll_scale != 1.0 {
            depth = (depth * self.finger_roll_scale).clamp(0.0, 58.0);
        }
        let lfo = (TAU * self.phase).sin();

        let cents_offset = env * depth * lfo;
        let centroid_mod = env * (0.08 * lfo + 0.04 * env);
        (cents_offset, centroid_mod)
    }
}

/// Tracks onset pitch settle (15–60 ms), release pitch sag (-3 to -8 cents),
/// and melodic interval gravity.
#[derive(Debug, Clone)]
pub struct MicroIntonation {
    last_note: Option<u8>,
    onset_scoop_cents: f64,
    settle_tau: f64,
    interval_gravity_cents: f64,
    releasing: bool,
    release_progress: f64,
}

impl Default for MicroIntonation {
    fn default() -> Self {
        Self::new()
    }
}

impl MicroIntonation {
    /// Creates a new `MicroIntonation` tracker.
    pub fn new() -> Self {
        Self {
            last_note: None,
            onset_scoop_cents: 0.0,
            settle_tau: 0.030,
            interval_gravity_cents: 0.0,
            releasing: false,
            release_progress: 0.0,
        }
    }

    /// Initializes onset settle and melodic interval gravity on note attack.
    pub fn note_on(&mut self, midi_note: u8, velocity: f64) {
        let vel = clamp_unit(velocity);
        self.releasing = false;
        self.release_progress = 0.0;

        // Settle time constant in [15 ms, 60 ms]: softer attacks settle slower.
        self.settle_tau = (0.060 - 0.045 * vel).clamp(0.015, 0.060);
        // Slight flat scoop on attack that settles toward 0 cents.
        self.onset_scoop_cents = -4.0 - 6.0 * (1.0 - vel);

        if let Some(prev) = self.last_note {
            let semis = (midi_note as i16 - prev as i16) as f64;
            // Ascending leaps pull slightly sharp (+), descending leaps settle slightly (-).
            self.interval_gravity_cents = (semis * 0.35).clamp(-5.0, 5.0);
        } else {
            self.interval_gravity_cents = 0.0;
        }
        self.last_note = Some(midi_note);
    }

    /// Enters release phase where dropping pressure induces `-3` to `-8` cents sag.
    pub fn note_off(&mut self) {
        self.releasing = true;
    }

    /// Advances micro-intonation over `dt` seconds and returns pitch offset in cents.
    pub fn step(&mut self, dt: f64, pressure: f64) -> f64 {
        let dt = sanitize(dt, 0.0).max(0.0);
        let p = clamp_unit(pressure);
        if dt > 0.0 {
            let settle_decay = (-dt / self.settle_tau.max(0.005)).exp();
            self.onset_scoop_cents *= settle_decay;
            self.interval_gravity_cents *= (-dt / 0.350).exp();

            if self.releasing {
                self.release_progress = (self.release_progress + dt / 0.080).min(1.0);
            } else {
                self.release_progress = 0.0;
            }
        }

        let release_sag = if self.releasing {
            self.release_progress * (-3.0 - 5.0 * (1.0 - p))
        } else {
            0.0
        };

        self.onset_scoop_cents + self.interval_gravity_cents + release_sag
    }
}

/// Slow player-sway (~0.2–0.35 Hz) modulating stereo early-reflection offset
/// and high-frequency beaming factor (`0.8..1.2`).
#[derive(Clone)]
pub struct DirectionalRadiation {
    phase: f64,
    sway_hz: f64,
    pink: PinkNoise,
}

impl std::fmt::Debug for DirectionalRadiation {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("DirectionalRadiation")
            .field("phase", &self.phase)
            .field("sway_hz", &self.sway_hz)
            .finish()
    }
}

impl DirectionalRadiation {
    /// Creates a deterministic `DirectionalRadiation` model from `seed`.
    pub fn new(seed: u64) -> Self {
        let mut rng = Rng::new(seed ^ 0xA24B_AED4_963E_E407);
        let sway_hz = 0.275 + 0.075 * rng.next_bipolar(); // [0.20, 0.35] Hz
        Self {
            phase: rng.next_unipolar(),
            sway_hz,
            pink: PinkNoise::new(seed.wrapping_add(3)),
        }
    }

    /// Advances sway over `dt` seconds and returns `(stereo_offset, hf_beaming)`
    /// where `stereo_offset` is in `[-0.35, 0.35]` and `hf_beaming` is in `[0.8, 1.2]`.
    pub fn step(&mut self, dt: f64) -> (f64, f64) {
        let dt = sanitize(dt, 0.0).max(0.0);
        if dt > 0.0 {
            self.phase = (self.phase + self.sway_hz * dt).rem_euclid(1.0);
        }
        let sway = (TAU * self.phase).sin();
        let wander = self.pink.next().clamp(-1.0, 1.0);
        let stereo_offset = (0.30 * sway + 0.05 * wander).clamp(-0.35, 0.35);
        let hf_beaming = (1.0 + 0.18 * sway + 0.02 * wander).clamp(0.8, 1.2);
        (stereo_offset, hf_beaming)
    }
}

/// Per-frame unified expression output produced by [`PlayerState::step`].
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct PlayerFrame {
    pub bow_pos: f64,
    pub bow_dir: f64,
    pub frog_weight: f64,
    pub coast_gain: f64,
    pub air: f64,
    pub pressure_sag: f64,
    pub vibrato_cents: f64,
    pub centroid_mod: f64,
    pub intonation_cents: f64,
    pub total_pitch_cents: f64,
    pub stereo_offset: f64,
    pub hf_beaming: f64,
    /// Smoothed normalized expression slope `d(expr)/dt` in `[-1.0, 1.0]` (`0.0` in `Manual`).
    pub expr_slope: f64,
    /// Distilled attack/swell brightness bloom in `[0.0, 0.25]` triggered on `d(expr)/dt > 0`.
    pub attack_bloom: f64,
    /// Distilled formant / vocal-tract co-modulation in `[-0.25, 0.25]`
    /// (coupled to expression swell, attack slope, register, and vibrato phase).
    pub formant_comod: f64,
    /// Distilled embouchure / lip-tension co-modulation in `[-0.20, 0.20]`
    /// (register-dependent firming + expression pressure support).
    pub embouchure_comod: f64,
    /// Distilled breathy/subtone co-modulation in `[-0.25, 0.25]`
    /// (anti-correlated with expression and attack slope).
    pub subtone_comod: f64,
    /// Distilled dynamic bow-position shift in `[-0.18, 0.18]`
    /// (negative = sul ponticello on forte/attack, positive = sul tasto on piano).
    pub bow_pos_comod: f64,
    /// Distilled dynamic bow-pressure co-modulation in `[-0.18, 0.18]`
    /// (coupled to register and attack slope).
    pub bow_pressure_comod: f64,
}

/// Arrangement-aware physical playing-technique adaptation deltas (Moonshot 17).
///
/// Shifts physical technique parameters (not post-EQ) as `mix_density` moves from
/// `0.0` (intimate solo — exact bit-identical zero deltas) to `1.0` (dense orchestral/band mix):
/// - Bowed strings: shifts bow closer to bridge (`bow_pos_delta < 0`, sul ponticello) and raises
///   projection bow weight (`bow_pressure_delta > 0`) inside the Schelleng window.
/// - Brass & reeds: firms embouchure/lip tension (`embouchure_delta > 0`), shifts oral-tract
///   `F2` projection forward (`formant_delta > 0`), trims diffuse subtone (`subtone_delta < 0`),
///   and lifts projection brilliance (`centroid_delta > 0`).
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct MixContext {
    /// Effective smoothed mix density in `[0.0, 1.0]`.
    pub density: f64,
    /// Bow-position technique shift (negative = sul ponticello toward bridge).
    pub bow_pos_delta: f64,
    /// Bow-pressure projection shift (positive = firmer weight inside Schelleng window).
    pub bow_pressure_delta: f64,
    /// Brass/reed embouchure/lip-tension firming delta (positive = firmer).
    pub embouchure_delta: f64,
    /// Oral-tract `F2` projection shift (positive = forward projection).
    pub formant_delta: f64,
    /// Diffuse subtone trim (negative = cleaner focused core in dense mixes).
    pub subtone_delta: f64,
    /// Projection brilliance shift folded into `centroid_mod` (positive = cuts through mix).
    pub centroid_delta: f64,
}

impl MixContext {
    /// Computes physical playing-technique deltas for an effective density in `[0.0, 1.0]`.
    /// When `density <= 0.0`, every field is exact `0.0`.
    #[inline]
    pub fn from_density(density: f64) -> Self {
        let d = clamp_unit(density);
        if d <= 0.0 {
            return Self::default();
        }
        Self {
            density: d,
            bow_pos_delta: -0.09 * d,
            bow_pressure_delta: 0.08 * d,
            embouchure_delta: 0.09 * d,
            formant_delta: 0.10 * d,
            subtone_delta: -0.12 * d,
            centroid_delta: 0.07 * d,
        }
    }
}

/// Control-rate ensemble summary broadcast across active voices by [`CrossVoiceCoupler`]
/// (Moonshot 13: Performer-Level Cross-Source Interaction).
///
/// Zero heap allocations (`Copy`), deterministic, safe to construct every control tick.
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct EnsembleContext {
    /// Number of currently sounding voices in the ensemble.
    pub active_count: u16,
    /// Lowest sounding MIDI pitch (`0..=127`), or `None` if no voice is active.
    pub bass_midi: Option<u8>,
    /// Mean static + wander pitch detune (in cents) of the active bass voice(s).
    pub bass_cents: f64,
    /// Ensemble mean vibrato phase vector `sin(theta)` in `[-1.0, 1.0]`.
    pub avg_vibrato_phase_sin: f64,
    /// Ensemble mean vibrato phase vector `cos(theta)` in `[-1.0, 1.0]`.
    pub avg_vibrato_phase_cos: f64,
    /// Count of voices currently executing a bow reversal or taking a catch-breath.
    pub active_breaths_or_reversals: u16,
}

impl EnsembleContext {
    /// Kuramoto phase coherence order parameter `R = sqrt(avg_sin^2 + avg_cos^2)` in `[0.0, 1.0]`.
    #[inline]
    pub fn vibrato_coherence(&self) -> f64 {
        if self.active_count < 2 {
            return 0.0;
        }
        (self.avg_vibrato_phase_sin * self.avg_vibrato_phase_sin
            + self.avg_vibrato_phase_cos * self.avg_vibrato_phase_cos)
            .sqrt()
            .clamp(0.0, 1.0)
    }
}

/// Zero-allocation stack accumulator for building an [`EnsembleContext`] at control rate.
#[derive(Debug, Clone, Copy, Default)]
pub struct EnsembleContextBuilder {
    active_count: u16,
    bass_midi: Option<u8>,
    bass_cents_sum: f64,
    bass_count: u16,
    sin_sum: f64,
    cos_sum: f64,
    reversals: u16,
}

impl EnsembleContextBuilder {
    /// Creates an empty control-rate accumulator.
    #[inline]
    pub fn new() -> Self {
        Self::default()
    }

    /// Accumulates one active sounding voice's control state (zero allocations).
    #[inline]
    pub fn push(
        &mut self,
        midi_note: Option<u8>,
        detune_cents: f64,
        vibrato_phase_rad: f64,
        reversing_or_breathing: bool,
    ) {
        self.active_count = self.active_count.saturating_add(1);
        let det = sanitize(detune_cents, 0.0);
        if let Some(m) = midi_note {
            match self.bass_midi {
                None => {
                    self.bass_midi = Some(m);
                    self.bass_cents_sum = det;
                    self.bass_count = 1;
                }
                Some(b) if m < b => {
                    self.bass_midi = Some(m);
                    self.bass_cents_sum = det;
                    self.bass_count = 1;
                }
                Some(b) if m == b => {
                    self.bass_cents_sum += det;
                    self.bass_count = self.bass_count.saturating_add(1);
                }
                Some(_) => {}
            }
        }
        let (s, c) = sanitize(vibrato_phase_rad, 0.0).sin_cos();
        self.sin_sum += s;
        self.cos_sum += c;
        if reversing_or_breathing {
            self.reversals = self.reversals.saturating_add(1);
        }
    }

    /// Finalizes the accumulated [`EnsembleContext`].
    #[inline]
    pub fn finish(self) -> EnsembleContext {
        if self.active_count == 0 {
            return EnsembleContext::default();
        }
        let inv_n = 1.0 / (self.active_count as f64);
        let bass_cents = if self.bass_count > 0 {
            self.bass_cents_sum / (self.bass_count as f64)
        } else {
            0.0
        };
        EnsembleContext {
            active_count: self.active_count,
            bass_midi: self.bass_midi,
            bass_cents,
            avg_vibrato_phase_sin: self.sin_sum * inv_n,
            avg_vibrato_phase_cos: self.cos_sum * inv_n,
            active_breaths_or_reversals: self.reversals,
        }
    }
}

/// Deterministic base-2 Van der Corput sequence in `[0.0, 1.0)` for maximally even section staggering.
#[inline]
fn van_der_corput_2(mut n: usize) -> f64 {
    let mut out = 0.0_f64;
    let mut denom = 0.5_f64;
    while n > 0 {
        if (n & 1) != 0 {
            out += denom;
        }
        n >>= 1;
        denom *= 0.5;
    }
    out
}

/// Deterministic per-voice polarity in `[-1.0, +1.0]` (never zero) to break exact in-phase lock.
#[inline]
fn voice_polarity(voice_id: usize) -> f64 {
    let sign = if voice_id % 2 == 0 { 1.0 } else { -1.0 };
    let pair = (voice_id / 2) as f64;
    let mag = 1.0 - 0.55 * (pair * 0.618_033_988_749_895).fract();
    sign * mag
}

/// Zero-allocation, deterministic performer-level cross-source coupler (Moonshot 13).
///
/// Coordinates section musicians at control rate via [`EnsembleContext`]:
/// 1. **Vibrato Phase Anti-Locking:** Repels each voice's vibrato rate away from the
///    ensemble mean phase vector `(avg_sin, avg_cos)` to eliminate synthetic chorus/flanging.
/// 2. **Breath & Bow-Change Staggering:** Staggers turnaround thresholds and defers reversals
///    when another section member is currently coasting/inhaling (`active_breaths_or_reversals > 0`).
/// 3. **Bass-Rooted 5-Limit Just-Intonation Harmonic Gravity:** Smoothly pulls sustained
///    consonances (`note_age > 120 ms`) toward pure integer ratios relative to `bass_midi`.
///
/// Defaults to `cross_coupling = 0.0` for bit-identical solo renders.
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct CrossVoiceCoupler {
    /// Cross-voice coupling strength in `[0.0, 1.0]` (`0.0` = exact bit-identical no-op).
    pub cross_coupling: f64,
}

impl CrossVoiceCoupler {
    /// Creates a new `CrossVoiceCoupler` with `cross_coupling` clamped to `[0.0, 1.0]`.
    #[inline]
    pub fn new(cross_coupling: f64) -> Self {
        Self {
            cross_coupling: clamp_unit(cross_coupling),
        }
    }

    /// Sets cross-voice coupling strength in `[0.0, 1.0]`.
    #[inline]
    pub fn set_cross_coupling(&mut self, amount: f64) {
        self.cross_coupling = clamp_unit(amount);
    }

    /// Builds an [`EnsembleContext`] from a slice of [`PlayerState`] instances (zero allocations).
    pub fn build_context_from_players(
        players: &[PlayerState],
        sounding: &[bool],
    ) -> EnsembleContext {
        let mut builder = EnsembleContextBuilder::new();
        for (i, ps) in players.iter().enumerate() {
            let is_sounding = sounding.get(i).copied().unwrap_or(true);
            if is_sounding {
                builder.push(
                    ps.active_midi_note(),
                    0.0,
                    ps.vibrato_phase_rad(),
                    ps.is_reversing_or_breathing(),
                );
            }
        }
        builder.finish()
    }

    /// Computes repulsive vibrato frequency nudge (Hz) pushing `voice_id`'s phase away
    /// from the ensemble mean phase vector `(avg_sin, avg_cos)`.
    /// Returns exact `0.0` when `cross_coupling == 0.0` or `active_count < 2`.
    #[inline]
    pub fn vibrato_rate_nudge_hz(
        &self,
        voice_id: usize,
        phase_rad: f64,
        ctx: &EnsembleContext,
    ) -> f64 {
        let c = clamp_unit(self.cross_coupling);
        if c <= 0.0 || ctx.active_count < 2 {
            return 0.0;
        }
        let (sin_i, cos_i) = sanitize(phase_rad, 0.0).sin_cos();
        // Repulsive Kuramoto term: R * sin(theta_i - Psi) = sin_i * avg_cos - cos_i * avg_sin
        let repulse = sin_i * ctx.avg_vibrato_phase_cos - cos_i * ctx.avg_vibrato_phase_sin;
        // Positive alignment with mean vector triggers deterministic symmetry breaking
        let align = (cos_i * ctx.avg_vibrato_phase_cos + sin_i * ctx.avg_vibrato_phase_sin).max(0.0);
        let pol = voice_polarity(voice_id);
        let raw_nudge = 0.85 * repulse + 0.75 * pol * align;
        (raw_nudge * c).clamp(-1.1, 1.1)
    }

    /// Computes staggered bow turnaround bounds `(low_turn, high_turn, speed_scale)` for `voice_id`.
    /// Defers turnaround when another section member is currently reversing (`other_reversals > 0`).
    /// Returns exact `(0.04, 0.96, 1.0)` when `cross_coupling == 0.0` or `active_count < 2`.
    #[inline]
    pub fn bow_reversal_bounds(
        &self,
        voice_id: usize,
        is_self_reversing: bool,
        ctx: &EnsembleContext,
    ) -> (f64, f64, f64) {
        let c = clamp_unit(self.cross_coupling);
        if c <= 0.0 || ctx.active_count < 2 {
            return (0.04, 0.96, 1.0);
        }
        let stagger = van_der_corput_2(voice_id);
        let mut high_turn = 0.96 - 0.22 * c * stagger;
        let mut low_turn = 0.04 + 0.22 * c * stagger;
        let mut speed_scale = 1.0;

        let other_reversals = ctx
            .active_breaths_or_reversals
            .saturating_sub(if is_self_reversing { 1 } else { 0 });
        if other_reversals > 0 {
            // Another section player is reversing/inhaling: extend runway & gently slow approach
            high_turn = (high_turn + 0.045 * c).min(0.992);
            low_turn = (low_turn - 0.045 * c).max(0.008);
            speed_scale = 1.0 - 0.30 * c;
        }
        (low_turn, high_turn, speed_scale)
    }

    /// Computes breath depletion pacing factor in `[0.65, 1.2]` so wind/brass section
    /// members stagger their lung depletion and avoid simultaneous catch-breaths.
    /// Returns exact `1.0` when `cross_coupling == 0.0` or `active_count < 2`.
    #[inline]
    pub fn breath_depletion_scale(
        &self,
        voice_id: usize,
        is_self_breathing: bool,
        air: f64,
        ctx: &EnsembleContext,
    ) -> f64 {
        let c = clamp_unit(self.cross_coupling);
        if c <= 0.0 || ctx.active_count < 2 {
            return 1.0;
        }
        let stagger = van_der_corput_2(voice_id);
        let mut scale = 1.0 + 0.14 * c * (stagger - 0.5);
        let other_reversals = ctx
            .active_breaths_or_reversals
            .saturating_sub(if is_self_breathing { 1 } else { 0 });
        if other_reversals > 0 && clamp_unit(air) < 0.45 {
            scale *= 1.0 - 0.25 * c;
        }
        scale.clamp(0.65, 1.25)
    }

    /// Computes bass-rooted 5-limit Just-Intonation pitch pull (cents) for `midi_note`.
    ///
    /// Strictly `0.0` on fast passages (`note_age_sec <= 0.120`), solo calls (`active_count < 2`),
    /// the bass voice itself (`midi_note <= bass_midi`), or when `cross_coupling == 0.0`.
    /// Smoothly ramps in after `120 ms` (`tau = 140 ms`) toward pure 5-limit integer ratios
    /// (e.g. Major 3rd `5:4` = `-13.69c`, Minor 3rd `6:5` = `+15.64c`, Perfect 5th `3:2` = `+1.96c`).
    #[inline]
    pub fn ji_gravity_cents(
        &self,
        midi_note: u8,
        note_age_sec: f64,
        player_cents: f64,
        ctx: &EnsembleContext,
    ) -> f64 {
        let c = clamp_unit(self.cross_coupling);
        let age = sanitize(note_age_sec, 0.0);
        if c <= 0.0 || ctx.active_count < 2 || age <= 0.120 {
            return 0.0;
        }
        let Some(bass_midi) = ctx.bass_midi else {
            return 0.0;
        };
        if midi_note <= bass_midi {
            return 0.0;
        }
        let interval = (midi_note as i32 - bass_midi as i32).rem_euclid(12);
        let ji_offset = match interval {
            0 => 0.0_f64,        // Octave (2:1)
            3 => 15.641_287,     // Minor 3rd (6:5)
            4 => -13.686_286,    // Major 3rd (5:4)
            5 => -1.955_001,     // Perfect 4th (4:3)
            7 => 1.955_001,      // Perfect 5th (3:2)
            8 => 13.686_286,     // Minor 6th (8:5)
            9 => -15.641_287,    // Major 6th (5:3)
            _ => return 0.0,
        };
        let ramp = 1.0 - (-(age - 0.120) / 0.140).exp();
        let target = sanitize(ctx.bass_cents, 0.0) + ji_offset;
        (target - sanitize(player_cents, 0.0)) * (c * ramp)
    }
}

/// Unified virtual player expression controller with live CC override tracking.
#[derive(Debug, Clone)]
pub struct PlayerState {
    pub bow_arm: BowArmState,
    pub lung: LungTankState,
    pub vibrato: VibratoBloom,
    pub intonation: MicroIntonation,
    pub radiation: DirectionalRadiation,
    /// Autonomous expression amount in `[0.0, 1.0]` (default `0.75`).
    pub virtual_player: f64,
    /// Expression blending mode (default [`ExpressionMode::Hybrid`]).
    pub mode: ExpressionMode,
    /// Arrangement mix density in `[0.0, 1.0]` (`0.0` = intimate solo default, exact no-op).
    pub mix_density: f64,
    /// Performer-level cross-voice coupling strength in `[0.0, 1.0]` (`0.0` = solo default).
    pub cross_coupling: f64,
    mix_density_smooth: f64,
    note_age_sec: f64,
    ji_cents_smooth: f64,
    cc_vibrato_override: Option<f64>,
    cc_pressure_override: Option<f64>,
    cc_centroid_override: Option<f64>,
    last_midi_note: Option<u8>,
    expr_fast: f64,
    expr_slow: f64,
    expr_initialized: bool,
}

impl PlayerState {
    /// Creates a deterministic `PlayerState` with `virtual_player = 0.75`, `Hybrid` mode,
    /// `mix_density = 0.0`, and `cross_coupling = 0.0`.
    pub fn new(seed: u64) -> Self {
        Self {
            bow_arm: BowArmState::new(),
            lung: LungTankState::new(),
            vibrato: VibratoBloom::new(seed),
            intonation: MicroIntonation::new(),
            radiation: DirectionalRadiation::new(seed.wrapping_add(17)),
            virtual_player: 0.75,
            mode: ExpressionMode::Hybrid,
            mix_density: 0.0,
            cross_coupling: 0.0,
            mix_density_smooth: 0.0,
            note_age_sec: 0.0,
            ji_cents_smooth: 0.0,
            cc_vibrato_override: None,
            cc_pressure_override: None,
            cc_centroid_override: None,
            last_midi_note: None,
            expr_fast: 0.0,
            expr_slow: 0.0,
            expr_initialized: false,
        }
    }

    /// Sets arrangement mix density in `[0.0, 1.0]` (slewed with a `25 ms` one-pole filter
    /// inside [`Self::step`] so live sidechain or CC automation never clicks).
    #[inline]
    pub fn set_mix_density(&mut self, density: f64) {
        self.mix_density = clamp_unit(density);
    }

    /// Returns the target arrangement mix density in `[0.0, 1.0]`.
    #[inline]
    pub fn mix_density(&self) -> f64 {
        clamp_unit(self.mix_density)
    }

    /// Returns the current smoothed [`MixContext`] physical technique deltas.
    #[inline]
    pub fn mix_context(&self) -> MixContext {
        let vp = match self.mode {
            ExpressionMode::Auto | ExpressionMode::Hybrid => clamp_unit(self.virtual_player),
            ExpressionMode::Manual => 0.0,
        };
        if vp <= 0.0 || self.mix_density_smooth <= 0.0 {
            MixContext::default()
        } else {
            MixContext::from_density(self.mix_density_smooth * vp)
        }
    }

    /// Sets performer-level cross-voice coupling strength in `[0.0, 1.0]` (`0.0` = bit-identical solo).
    #[inline]
    pub fn set_cross_coupling(&mut self, coupling: f64) {
        self.cross_coupling = clamp_unit(coupling);
    }

    /// Returns the configured cross-voice coupling strength in `[0.0, 1.0]`.
    #[inline]
    pub fn cross_coupling(&self) -> f64 {
        clamp_unit(self.cross_coupling)
    }

    /// Returns `true` while this player is executing a bow reversal coast or taking a catch-breath.
    #[inline]
    pub fn is_reversing_or_breathing(&self) -> bool {
        self.bow_arm.is_coasting() || self.lung.breath_intake > 0.0
    }

    /// Returns this player's current vibrato oscillator phase in radians `[0, 2π)`.
    #[inline]
    pub fn vibrato_phase_rad(&self) -> f64 {
        self.vibrato.phase_rad()
    }

    /// Returns the most recently triggered MIDI note, if any.
    #[inline]
    pub fn active_midi_note(&self) -> Option<u8> {
        self.last_midi_note
    }

    /// Triggers note-on phrasing across bow arm, vibrato bloom, and micro-intonation.
    pub fn note_on(&mut self, midi_note: u8, velocity: f64, detached: bool) {
        let vel = clamp_unit(velocity);
        let style = clamp_unit(self.virtual_player);
        self.last_midi_note = Some(midi_note);
        self.note_age_sec = 0.0;
        self.ji_cents_smooth = 0.0;
        self.bow_arm.reverse_on_note(detached);
        self.vibrato.note_on(vel, style);
        self.intonation.note_on(midi_note, vel);
    }

    /// Configures bowed-string `FingerRoll` vibrato scaling for the active note (`Δf/f ∝ -ΔL/L`),
    /// suppressing fingertip vibrato cleanly on open strings (`[55, 62, 69, 76]` violin / `[36, 43, 50, 57]` cello).
    #[inline]
    pub fn set_string_finger_roll(&mut self, midi_note: u8, open_strings: [u8; 4], is_open_string: bool) {
        self.vibrato.set_finger_roll(midi_note, open_strings, is_open_string);
    }

    /// Triggers note-off release sag in micro-intonation.
    pub fn note_off(&mut self) {
        self.intonation.note_off();
    }

    /// Records a normalized `[0.0, 1.0]` MIDI CC override:
    /// - CC 1 (Mod Wheel): vibrato depth scale
    /// - CC 2 / CC 11 (Breath / Expression): pressure override
    /// - CC 74 (Brightness): centroid modulation override
    pub fn cc_override(&mut self, cc: u8, value: f64) {
        let v = clamp_unit(value);
        match cc {
            1 => self.cc_vibrato_override = Some(v),
            2 | 11 => self.cc_pressure_override = Some(v),
            74 => self.cc_centroid_override = Some(v),
            _ => {}
        }
    }

    /// Clears all live CC overrides so autonomous phrasing resumes cleanly.
    pub fn clear_cc_overrides(&mut self) {
        self.cc_vibrato_override = None;
        self.cc_pressure_override = None;
        self.cc_centroid_override = None;
    }

    /// Advances all player subsystems by `dt` seconds and returns the unified [`PlayerFrame`].
    pub fn step(&mut self, dt: f64, sounding: bool, bow_speed: f64, pressure: f64) -> PlayerFrame {
        self.step_inner(dt, sounding, bow_speed, pressure, None)
    }

    /// Advances all player subsystems by `dt` seconds with performer-level cross-voice interaction
    /// driven by `ctx` (Moonshot 13). When `self.cross_coupling == 0.0`, output is exact
    /// bit-identical to [`Self::step`].
    pub fn step_coupled(
        &mut self,
        dt: f64,
        sounding: bool,
        bow_speed: f64,
        pressure: f64,
        voice_id: usize,
        ctx: &EnsembleContext,
    ) -> PlayerFrame {
        if clamp_unit(self.cross_coupling) <= 0.0 && self.ji_cents_smooth == 0.0 {
            return self.step_inner(dt, sounding, bow_speed, pressure, None);
        }
        self.step_inner(dt, sounding, bow_speed, pressure, Some((voice_id, ctx)))
    }

    fn step_inner(
        &mut self,
        dt: f64,
        sounding: bool,
        bow_speed: f64,
        pressure: f64,
        ensemble: Option<(usize, &EnsembleContext)>,
    ) -> PlayerFrame {
        let vp = match self.mode {
            ExpressionMode::Auto | ExpressionMode::Hybrid => clamp_unit(self.virtual_player),
            ExpressionMode::Manual => 0.0,
        };

        let eff_pressure = match self.mode {
            ExpressionMode::Auto => clamp_unit(pressure),
            ExpressionMode::Hybrid | ExpressionMode::Manual => {
                self.cc_pressure_override.unwrap_or_else(|| clamp_unit(pressure))
            }
        };

        let dt_safe = sanitize(dt, 0.0).max(0.0);
        if sounding {
            self.note_age_sec += dt_safe;
        }

        // Moonshot 17: 25 ms one-pole slew on mix_density (exact 0.0 fast-path for solo default).
        let target_mix = clamp_unit(self.mix_density);
        if dt_safe > 0.0 && (target_mix > 0.0 || self.mix_density_smooth > 0.0) {
            let a_mix = (1.0 - (-dt_safe / 0.025).exp()).clamp(0.0, 1.0);
            self.mix_density_smooth += a_mix * (target_mix - self.mix_density_smooth);
            if target_mix == 0.0 && self.mix_density_smooth < 1e-12 {
                self.mix_density_smooth = 0.0;
            }
        }
        let mix_eff = match self.mode {
            ExpressionMode::Manual => 0.0,
            ExpressionMode::Auto | ExpressionMode::Hybrid => {
                if self.mix_density_smooth > 0.0 && vp > 0.0 {
                    self.mix_density_smooth * vp
                } else {
                    0.0
                }
            }
        };

        let tracked_expr = if sounding { eff_pressure } else { 0.0 };
        if !self.expr_initialized || dt_safe <= 0.0 {
            self.expr_fast = tracked_expr;
            self.expr_slow = tracked_expr;
            self.expr_initialized = true;
        } else {
            let a_fast = (1.0 - (-dt_safe / 0.012).exp()).clamp(0.0, 1.0);
            let a_slow = (1.0 - (-dt_safe / 0.065).exp()).clamp(0.0, 1.0);
            self.expr_fast += a_fast * (tracked_expr - self.expr_fast);
            self.expr_slow += a_slow * (tracked_expr - self.expr_slow);
        }

        // Band-limited expression rate-of-change proxy in [-1, 1] (zero on steady sustain).
        let raw_slope_norm = (((self.expr_fast - self.expr_slow) / 0.053) / 2.5)
            .tanh()
            .clamp(-1.0, 1.0);
        let reg_norm = self
            .last_midi_note
            .map_or(0.0, |m| ((m as f64 - 60.0) / 24.0).clamp(-1.0, 1.0));

        // Moonshot 13: Performer-level cross-voice interaction (bit-identical no-op when uncoupled).
        let coupling = if vp > 0.0 {
            clamp_unit(self.cross_coupling)
        } else {
            0.0
        };
        let (raw_vib_cents, raw_centroid, ji_target_cents) =
            if let Some((voice_id, ctx)) = ensemble {
                if coupling > 0.0 && ctx.active_count >= 2 {
                    let coupler = CrossVoiceCoupler::new(coupling);
                    let (lo_turn, hi_turn, bow_scale) =
                        coupler.bow_reversal_bounds(voice_id, self.bow_arm.is_coasting(), ctx);
                    self.bow_arm
                        .advance_coupled(dt_safe, bow_speed, lo_turn, hi_turn, bow_scale);

                    let breath_scale = coupler.breath_depletion_scale(
                        voice_id,
                        self.lung.breath_intake > 0.0,
                        self.lung.air,
                        ctx,
                    );
                    self.lung
                        .step_coupled(dt_safe, sounding, eff_pressure, breath_scale);

                    let vib_nudge_hz =
                        coupler.vibrato_rate_nudge_hz(voice_id, self.vibrato.phase_rad(), ctx);
                    let (vc, cm) = self.vibrato.step_with_rate_nudge(dt_safe, vib_nudge_hz);

                    let ji = if sounding {
                        self.last_midi_note.map_or(0.0, |m| {
                            coupler.ji_gravity_cents(m, self.note_age_sec, 0.0, ctx)
                        })
                    } else {
                        0.0
                    };
                    (vc, cm, ji)
                } else {
                    self.bow_arm.advance(dt_safe, bow_speed);
                    self.lung.step(dt_safe, sounding, eff_pressure);
                    let (vc, cm) = self.vibrato.step(dt_safe);
                    (vc, cm, 0.0)
                }
            } else {
                self.bow_arm.advance(dt_safe, bow_speed);
                self.lung.step(dt_safe, sounding, eff_pressure);
                let (vc, cm) = self.vibrato.step(dt_safe);
                (vc, cm, 0.0)
            };

        if ji_target_cents != 0.0 || self.ji_cents_smooth != 0.0 {
            if dt_safe > 0.0 {
                let a_ji = (1.0 - (-dt_safe / 0.040).exp()).clamp(0.0, 1.0);
                self.ji_cents_smooth += a_ji * (ji_target_cents - self.ji_cents_smooth);
                if ji_target_cents == 0.0 && self.ji_cents_smooth.abs() < 1e-12 {
                    self.ji_cents_smooth = 0.0;
                }
            }
        }

        let raw_intonation_cents = self.intonation.step(dt_safe, eff_pressure);
        let (raw_stereo, raw_beaming) = self.radiation.step(dt_safe);

        let vib_scale = match self.mode {
            ExpressionMode::Auto => vp,
            ExpressionMode::Hybrid => self.cc_vibrato_override.unwrap_or(vp),
            ExpressionMode::Manual => self.cc_vibrato_override.unwrap_or(0.0),
        };

        let vibrato_cents = raw_vib_cents * vib_scale;
        let intonation_cents = if self.ji_cents_smooth != 0.0 && vp > 0.0 {
            raw_intonation_cents * vp + self.ji_cents_smooth
        } else {
            raw_intonation_cents * vp
        };
        let pressure_sag = self.lung.pressure_sag() * vp;
        let lung_pitch_droop = -12.0 * pressure_sag;

        // Moonshot 2 Phase 2: distilled virtuoso co-modulation laws (strictly 0.0 in Manual mode).
        // Moonshot 17: MixContext physical technique deltas folded in when mix_eff > 0.0
        // (exact bit-identical path when mix_eff == 0.0).
        let e_rel = (eff_pressure - 0.5).clamp(-0.5, 0.5);
        let slope_pos = raw_slope_norm.max(0.0);
        let vib_phase = (raw_vib_cents / 24.0).clamp(-1.0, 1.0);
        let expr_slope = if vp > 0.0 {
            (raw_slope_norm * vp).clamp(-1.0, 1.0)
        } else {
            0.0
        };
        let attack_bloom = if vp > 0.0 && sounding {
            (vp * 0.18 * slope_pos).clamp(0.0, 0.25)
        } else {
            0.0
        };

        let (formant_comod, embouchure_comod, subtone_comod, bow_pos_comod, bow_pressure_comod) =
            if mix_eff > 0.0 {
                let mc = MixContext::from_density(mix_eff);
                let fc = (vp
                    * (0.14 * e_rel + 0.08 * slope_pos + 0.06 * reg_norm + 0.05 * vib_phase)
                    - 0.06 * pressure_sag
                    + mc.formant_delta)
                    .clamp(-0.25, 0.25);
                let ec = (vp * (0.12 * reg_norm + 0.10 * e_rel + 0.04 * slope_pos)
                    - 0.08 * pressure_sag
                    + mc.embouchure_delta)
                    .clamp(-0.20, 0.20);
                let sc = (vp * (-0.22 * e_rel - 0.08 * slope_pos)
                    + 0.06 * pressure_sag
                    + mc.subtone_delta)
                    .clamp(-0.25, 0.25);
                let bpos = (vp * (-0.12 * e_rel - 0.05 * slope_pos - 0.04 * reg_norm)
                    + mc.bow_pos_delta)
                    .clamp(-0.18, 0.18);
                let bpres = (vp * (0.08 * reg_norm + 0.06 * slope_pos + 0.05 * e_rel)
                    + mc.bow_pressure_delta)
                    .clamp(-0.18, 0.18);
                (fc, ec, sc, bpos, bpres)
            } else {
                let fc = if vp > 0.0 {
                    (vp * (0.14 * e_rel + 0.08 * slope_pos + 0.06 * reg_norm + 0.05 * vib_phase)
                        - 0.06 * pressure_sag)
                        .clamp(-0.25, 0.25)
                } else {
                    0.0
                };
                let ec = if vp > 0.0 {
                    (vp * (0.12 * reg_norm + 0.10 * e_rel + 0.04 * slope_pos) - 0.08 * pressure_sag)
                        .clamp(-0.20, 0.20)
                } else {
                    0.0
                };
                let sc = if vp > 0.0 {
                    (vp * (-0.22 * e_rel - 0.08 * slope_pos) + 0.06 * pressure_sag)
                        .clamp(-0.25, 0.25)
                } else {
                    0.0
                };
                let bpos = if vp > 0.0 {
                    (vp * (-0.12 * e_rel - 0.05 * slope_pos - 0.04 * reg_norm)).clamp(-0.18, 0.18)
                } else {
                    0.0
                };
                let bpres = if vp > 0.0 {
                    (vp * (0.08 * reg_norm + 0.06 * slope_pos + 0.05 * e_rel)).clamp(-0.18, 0.18)
                } else {
                    0.0
                };
                (fc, ec, sc, bpos, bpres)
            };

        let distilled_centroid = if sounding {
            (0.06 * slope_pos + 0.025 * reg_norm).clamp(-0.08, 0.10)
        } else {
            0.0
        };
        let auto_centroid = if mix_eff > 0.0 && sounding {
            let mc = MixContext::from_density(mix_eff);
            ((raw_centroid + distilled_centroid).clamp(-0.22, 0.22) * vp + mc.centroid_delta)
                .clamp(-0.26, 0.26)
        } else {
            (raw_centroid + distilled_centroid).clamp(-0.22, 0.22) * vp
        };

        let centroid_mod = match self.mode {
            ExpressionMode::Auto => auto_centroid,
            ExpressionMode::Hybrid => {
                if let Some(cc_c) = self.cc_centroid_override {
                    ((cc_c - 0.5) * 0.4 + auto_centroid * 0.5).clamp(-0.30, 0.30)
                } else {
                    auto_centroid
                }
            }
            ExpressionMode::Manual => self.cc_centroid_override.map_or(0.0, |c| (c - 0.5) * 0.4),
        };

        let stereo_offset = raw_stereo * vp;
        let hf_beaming = 1.0 + (raw_beaming - 1.0) * vp;

        PlayerFrame {
            bow_pos: self.bow_arm.pos,
            bow_dir: self.bow_arm.dir,
            frog_weight: 1.0 + (self.bow_arm.frog_weight() - 1.0) * vp,
            coast_gain: 1.0 + (self.bow_arm.coast_gain() - 1.0) * vp,
            air: self.lung.air,
            pressure_sag,
            vibrato_cents,
            centroid_mod,
            intonation_cents,
            total_pitch_cents: vibrato_cents + intonation_cents + lung_pitch_droop,
            stereo_offset,
            hf_beaming,
            expr_slope,
            attack_bloom,
            formant_comod,
            embouchure_comod,
            subtone_comod,
            bow_pos_comod,
            bow_pressure_comod,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bow_reversal_triggers_coast_and_frog_weight_decreases_toward_tip() {
        let mut bow = BowArmState::new();
        bow.pos = 0.05;
        let frog_w = bow.frog_weight();
        bow.pos = 0.95;
        let tip_w = bow.frog_weight();
        assert!(frog_w > tip_w, "frog should be heavier than tip: {frog_w} vs {tip_w}");

        // Advance past 0.96 boundary -> should flip to up-bow (-1.0) and arm coast timer in [10, 25] ms
        bow.dir = 1.0;
        bow.advance(0.05, 1.0);
        assert_eq!(bow.dir, -1.0);
        assert!((bow.pos - 0.96).abs() < 1e-9);
        assert!(
            bow.coast_timer >= 0.010 && bow.coast_timer <= 0.025,
            "coast_timer out of [10, 25] ms: {}",
            bow.coast_timer
        );
        assert!(bow.coast_gain() < 1.0);

        // Detached note attack flips direction
        let prev_dir = bow.dir;
        bow.reverse_on_note(true);
        assert_eq!(bow.dir, -prev_dir);
    }

    #[test]
    fn lung_depletes_while_sounding_and_refills_after_120ms_gap() {
        let mut lung = LungTankState::new();
        assert_eq!(lung.pressure_sag(), 0.0);

        // Sound for 8 seconds at high pressure to deplete below 0.25
        for _ in 0..800 {
            lung.step(0.01, true, 1.0);
        }
        assert!(lung.air < 0.25, "air should deplete below 0.25, got {}", lung.air);
        assert!(lung.pressure_sag() > 0.0, "pressure_sag should engage when air < 0.25");

        let depleted_air = lung.air;
        // Short 80 ms gap (< 120 ms) should NOT refill yet
        for _ in 0..8 {
            lung.step(0.01, false, 0.0);
        }
        assert!(
            (lung.air - depleted_air).abs() < 1e-9,
            "air should not refill before 120 ms gap"
        );

        // Continue silence past 120 ms -> breath intake & refill
        for _ in 0..50 {
            lung.step(0.01, false, 0.0);
        }
        assert!(lung.air > depleted_air, "air should refill after >= 120 ms gap");
    }

    #[test]
    fn vibrato_bloom_has_delayed_onset_and_deterministic_drift() {
        let mut v1 = VibratoBloom::new(42);
        let mut v2 = VibratoBloom::new(42);
        v1.note_on(0.5, 0.5);
        v2.note_on(0.5, 0.5);

        // At t = 0..170 ms (< 180 ms min onset delay), vibrato must be zero
        for _ in 0..17 {
            let (c, m) = v1.step(0.01);
            let _ = v2.step(0.01);
            assert_eq!(c, 0.0);
            assert_eq!(m, 0.0);
        }

        // Advance to 800 ms -> vibrato should bloom and be identical for same seed
        let mut max_abs_cents = 0.0_f64;
        for _ in 0..63 {
            let (c1, m1) = v1.step(0.01);
            let (c2, m2) = v2.step(0.01);
            assert_eq!(c1, c2);
            assert_eq!(m1, m2);
            max_abs_cents = max_abs_cents.max(c1.abs());
        }
        assert!(max_abs_cents > 2.0, "vibrato should bloom after onset delay");
    }

    #[test]
    fn micro_intonation_settle_and_release_sag() {
        let mut micro = MicroIntonation::new();
        micro.note_on(60, 0.5);
        let initial = micro.step(0.001, 0.8);
        assert!(initial < -1.0, "expected initial flat scoop, got {initial}");

        // Settle over 300 ms
        let mut settled = initial;
        for _ in 0..30 {
            settled = micro.step(0.01, 0.8);
        }
        assert!(settled.abs() < 0.5, "expected pitch to settle near 0, got {settled}");

        // Release sag as pressure drops
        micro.note_off();
        let mut sag = 0.0;
        for _ in 0..15 {
            sag = micro.step(0.01, 0.0);
        }
        assert!(
            (-8.5..=-2.5).contains(&sag),
            "expected release sag in [-8, -3] cents, got {sag}"
        );
    }

    #[test]
    fn player_state_zero_nan_stability_and_modes() {
        let mut ps = PlayerState::new(1337);
        assert_eq!(ps.mode, ExpressionMode::Hybrid);
        assert!((ps.virtual_player - 0.75).abs() < 1e-12);

        ps.note_on(69, 0.8, true);
        // Feed extreme/non-finite values to verify NaN/Inf resilience
        let f_bad = ps.step(f64::NAN, true, f64::INFINITY, f64::NEG_INFINITY);
        assert!(f_bad.total_pitch_cents.is_finite());
        assert!(f_bad.hf_beaming.is_finite());
        assert!((0.8..=1.2).contains(&f_bad.hf_beaming));

        // Run 2000 frames in Hybrid, Auto, and Manual modes
        for i in 0..2000 {
            if i == 500 {
                ps.cc_override(1, 0.9);
                ps.mode = ExpressionMode::Auto;
            } else if i == 1000 {
                ps.mode = ExpressionMode::Manual;
            } else if i == 1500 {
                ps.note_off();
            }
            let f = ps.step(0.005, i < 1500, 0.7, 0.6);
            assert!(f.bow_pos.is_finite() && (0.0..=1.0).contains(&f.bow_pos));
            assert!(f.air.is_finite() && (0.0..=1.0).contains(&f.air));
            assert!(f.total_pitch_cents.is_finite());
            assert!(f.centroid_mod.is_finite());
            assert!(f.stereo_offset.is_finite());
            assert!(f.hf_beaming.is_finite() && (0.8..=1.2).contains(&f.hf_beaming));
            assert!(f.expr_slope.is_finite() && (-1.0..=1.0).contains(&f.expr_slope));
            assert!(f.attack_bloom.is_finite() && (0.0..=0.25).contains(&f.attack_bloom));
            assert!(f.formant_comod.is_finite() && (-0.25..=0.25).contains(&f.formant_comod));
            assert!(f.embouchure_comod.is_finite() && (-0.20..=0.20).contains(&f.embouchure_comod));
            assert!(f.subtone_comod.is_finite() && (-0.25..=0.25).contains(&f.subtone_comod));
            assert!(f.bow_pos_comod.is_finite() && (-0.18..=0.18).contains(&f.bow_pos_comod));
            assert!(f.bow_pressure_comod.is_finite() && (-0.18..=0.18).contains(&f.bow_pressure_comod));
        }
    }

    #[test]
    fn distilled_comodulation_dynamic_slope_register_vibrato_and_manual_bypass() {
        // 1. Determinism & smooth dynamic-slope attack bloom in Hybrid mode
        let mut ps_a = PlayerState::new(2026);
        let mut ps_b = PlayerState::new(2026);
        ps_a.note_on(76, 0.85, true); // E5 (upper register)
        ps_b.note_on(76, 0.85, true);

        // Prime at silence so attack rise produces positive d(expr)/dt
        let _ = ps_a.step(0.005, false, 0.0, 0.0);
        let _ = ps_b.step(0.005, false, 0.0, 0.0);

        let mut max_attack_bloom = 0.0_f64;
        let mut max_step_jump = 0.0_f64;
        let mut prev_formant = 0.0_f64;
        let mut vib_formant_min = f64::INFINITY;
        let mut vib_formant_max = f64::NEG_INFINITY;

        for i in 0..240 {
            // Fast 30 ms attack ramp from 0.1 -> 0.9, then steady sustain for vibrato bloom
            let p = if i < 6 { 0.1 + 0.8 * (i as f64 / 5.0) } else { 0.9 };
            let fa = ps_a.step(0.005, true, 0.6, p);
            let fb = ps_b.step(0.005, true, 0.6, p);
            assert_eq!(fa, fb, "distilled co-modulation must be deterministic per seed");

            assert!((-1.0..=1.0).contains(&fa.expr_slope));
            assert!((0.0..=0.25).contains(&fa.attack_bloom));
            assert!((-0.25..=0.25).contains(&fa.formant_comod));
            assert!((-0.20..=0.20).contains(&fa.embouchure_comod));
            assert!((-0.25..=0.25).contains(&fa.subtone_comod));
            assert!((-0.18..=0.18).contains(&fa.bow_pos_comod));
            assert!((-0.18..=0.18).contains(&fa.bow_pressure_comod));

            if i < 20 {
                max_attack_bloom = max_attack_bloom.max(fa.attack_bloom);
            }
            if i > 0 {
                max_step_jump = max_step_jump.max((fa.formant_comod - prev_formant).abs());
            }
            prev_formant = fa.formant_comod;

            // After vibrato onset (> 0.6 s = step 120), vibrato phase must gently modulate formant_comod
            if i >= 140 {
                vib_formant_min = vib_formant_min.min(fa.formant_comod);
                vib_formant_max = vib_formant_max.max(fa.formant_comod);
            }
        }
        assert!(
            max_attack_bloom > 0.02,
            "rising expression attack should trigger positive attack_bloom, got {max_attack_bloom}"
        );
        assert!(
            max_step_jump < 0.15,
            "co-modulation transitions should remain smooth, max step jump={max_step_jump}"
        );
        assert!(
            (vib_formant_max - vib_formant_min) > 0.01,
            "vibrato phase should smoothly couple into formant_comod, span={}",
            vib_formant_max - vib_formant_min
        );

        // 2. Register dependence: higher register firms embouchure & shifts bow pressure upward
        let mut ps_low = PlayerState::new(77);
        let mut ps_high = PlayerState::new(77);
        ps_low.note_on(48, 0.7, true);  // C3
        ps_high.note_on(84, 0.7, true); // C6
        let f_low = ps_low.step(0.01, true, 0.5, 0.6);
        let f_high = ps_high.step(0.01, true, 0.5, 0.6);
        assert!(
            f_high.embouchure_comod > f_low.embouchure_comod,
            "higher register should firm embouchure_comod: {} vs {}",
            f_high.embouchure_comod,
            f_low.embouchure_comod
        );
        assert!(
            f_high.bow_pressure_comod > f_low.bow_pressure_comod,
            "higher register should increase bow_pressure_comod: {} vs {}",
            f_high.bow_pressure_comod,
            f_low.bow_pressure_comod
        );

        // 3. Forte vs piano: forte moves bow_pos toward bridge (more negative) and lowers subtone
        let mut ps_pp = PlayerState::new(88);
        let mut ps_ff = PlayerState::new(88);
        ps_pp.note_on(64, 0.3, true);
        ps_ff.note_on(64, 0.9, true);
        let f_pp = ps_pp.step(0.01, true, 0.4, 0.2);
        let f_ff = ps_ff.step(0.01, true, 0.8, 0.9);
        assert!(
            f_ff.bow_pos_comod < f_pp.bow_pos_comod,
            "forte should shift bow_pos_comod sul ponticello (negative): {} vs {}",
            f_ff.bow_pos_comod,
            f_pp.bow_pos_comod
        );
        assert!(
            f_ff.subtone_comod < f_pp.subtone_comod,
            "forte should reduce subtone_comod relative to piano: {} vs {}",
            f_ff.subtone_comod,
            f_pp.subtone_comod
        );

        // 4. Manual mode MUST strictly bypass all distilled co-modulation laws (exact 0.0)
        let mut ps_man = PlayerState::new(2026);
        ps_man.mode = ExpressionMode::Manual;
        ps_man.note_on(84, 0.9, true);
        let _ = ps_man.step(0.005, false, 0.0, 0.0);
        for i in 0..160 {
            let p = if i < 6 { 0.1 + 0.8 * (i as f64 / 5.0) } else { 0.9 };
            let fm = ps_man.step(0.005, true, 0.8, p);
            assert_eq!(fm.expr_slope, 0.0);
            assert_eq!(fm.attack_bloom, 0.0);
            assert_eq!(fm.formant_comod, 0.0);
            assert_eq!(fm.embouchure_comod, 0.0);
            assert_eq!(fm.subtone_comod, 0.0);
            assert_eq!(fm.bow_pos_comod, 0.0);
            assert_eq!(fm.bow_pressure_comod, 0.0);
            assert_eq!(fm.centroid_mod, 0.0);
        }
    }

    fn assert_frame_bit_identical(a: &PlayerFrame, b: &PlayerFrame) {
        assert_eq!(a.bow_pos.to_bits(), b.bow_pos.to_bits());
        assert_eq!(a.bow_dir.to_bits(), b.bow_dir.to_bits());
        assert_eq!(a.frog_weight.to_bits(), b.frog_weight.to_bits());
        assert_eq!(a.coast_gain.to_bits(), b.coast_gain.to_bits());
        assert_eq!(a.air.to_bits(), b.air.to_bits());
        assert_eq!(a.pressure_sag.to_bits(), b.pressure_sag.to_bits());
        assert_eq!(a.vibrato_cents.to_bits(), b.vibrato_cents.to_bits());
        assert_eq!(a.centroid_mod.to_bits(), b.centroid_mod.to_bits());
        assert_eq!(a.intonation_cents.to_bits(), b.intonation_cents.to_bits());
        assert_eq!(a.total_pitch_cents.to_bits(), b.total_pitch_cents.to_bits());
        assert_eq!(a.stereo_offset.to_bits(), b.stereo_offset.to_bits());
        assert_eq!(a.hf_beaming.to_bits(), b.hf_beaming.to_bits());
        assert_eq!(a.expr_slope.to_bits(), b.expr_slope.to_bits());
        assert_eq!(a.attack_bloom.to_bits(), b.attack_bloom.to_bits());
        assert_eq!(a.formant_comod.to_bits(), b.formant_comod.to_bits());
        assert_eq!(a.embouchure_comod.to_bits(), b.embouchure_comod.to_bits());
        assert_eq!(a.subtone_comod.to_bits(), b.subtone_comod.to_bits());
        assert_eq!(a.bow_pos_comod.to_bits(), b.bow_pos_comod.to_bits());
        assert_eq!(a.bow_pressure_comod.to_bits(), b.bow_pressure_comod.to_bits());
    }

    #[test]
    fn mix_density_zero_and_uncoupled_defaults_are_bit_identical() {
        let mut ps_default = PlayerState::new(9001);
        let mut ps_explicit_zero = PlayerState::new(9001);
        let mut ps_uncoupled = PlayerState::new(9001);

        assert_eq!(ps_default.mix_density(), 0.0);
        assert_eq!(ps_default.cross_coupling(), 0.0);
        assert_eq!(ps_default.mix_context(), MixContext::default());

        ps_explicit_zero.set_mix_density(0.0);
        ps_uncoupled.set_mix_density(0.0);
        ps_uncoupled.set_cross_coupling(0.0);

        ps_default.note_on(64, 0.75, true);
        ps_explicit_zero.note_on(64, 0.75, true);
        ps_uncoupled.note_on(64, 0.75, true);

        let fake_ctx = EnsembleContext {
            active_count: 4,
            bass_midi: Some(60),
            bass_cents: 2.0,
            avg_vibrato_phase_sin: 0.7,
            avg_vibrato_phase_cos: 0.7,
            active_breaths_or_reversals: 2,
        };

        for i in 0..400 {
            if i == 300 {
                ps_default.note_off();
                ps_explicit_zero.note_off();
                ps_uncoupled.note_off();
            }
            let sounding = i < 300;
            let p = if i < 10 { 0.2 + 0.07 * i as f64 } else { 0.85 };
            let f_def = ps_default.step(0.005, sounding, 0.7, p);
            let f_zero = ps_explicit_zero.step(0.005, sounding, 0.7, p);
            let f_unc = ps_uncoupled.step_coupled(0.005, sounding, 0.7, p, 1, &fake_ctx);
            assert_frame_bit_identical(&f_def, &f_zero);
            assert_frame_bit_identical(&f_def, &f_unc);
        }
    }

    #[test]
    fn mix_density_physical_technique_adaptation_slews_smoothly_and_bypasses_manual() {
        let mut ps_solo = PlayerState::new(2027);
        let mut ps_dense = PlayerState::new(2027);
        ps_solo.note_on(64, 0.7, false);
        ps_dense.note_on(64, 0.7, false);

        // Engage dense mix context (0.85) mid-note and verify smooth 25 ms one-pole slew
        ps_dense.set_mix_density(0.85);
        let mut prev_bow_diff = 0.0_f64;
        let mut max_step_jump = 0.0_f64;
        let mut settled_solo = ps_solo.step(0.0, true, 0.6, 0.55);
        let mut settled_dense = ps_dense.step(0.0, true, 0.6, 0.55);
        // At dt == 0, slew has not moved yet -> exact bit-identical
        assert_frame_bit_identical(&settled_solo, &settled_dense);

        for i in 0..80 {
            // 80 * 5 ms = 400 ms (> 15 * tau)
            settled_solo = ps_solo.step(0.005, true, 0.6, 0.55);
            settled_dense = ps_dense.step(0.005, true, 0.6, 0.55);
            let bow_diff = settled_dense.bow_pos_comod - settled_solo.bow_pos_comod;
            if i > 0 {
                max_step_jump = max_step_jump.max((bow_diff - prev_bow_diff).abs());
            }
            // Monotonically shifts sul ponticello (more negative)
            assert!(
                bow_diff <= prev_bow_diff + 1e-12,
                "mix_density slew must shift monotonically, step {i}: {bow_diff} vs {prev_bow_diff}"
            );
            prev_bow_diff = bow_diff;
        }

        // Smooth 25 ms slew prevents sudden jumps on 5 ms ticks
        assert!(
            max_step_jump < 0.02,
            "25 ms slew should keep per-tick bow_pos jump small, got {max_step_jump}"
        );

        // Bowed strings: closer to bridge (sul ponticello = more negative) & higher bow projection
        assert!(
            settled_dense.bow_pos_comod < settled_solo.bow_pos_comod - 0.03,
            "dense mix must shift bow_pos_comod sul ponticello: {} vs {}",
            settled_dense.bow_pos_comod,
            settled_solo.bow_pos_comod
        );
        assert!(
            settled_dense.bow_pressure_comod > settled_solo.bow_pressure_comod + 0.025,
            "dense mix must raise bow_pressure_comod: {} vs {}",
            settled_dense.bow_pressure_comod,
            settled_solo.bow_pressure_comod
        );

        // Brass & reeds: firmer embouchure, forward F2 formant, trimmed subtone, brighter projection
        assert!(
            settled_dense.embouchure_comod > settled_solo.embouchure_comod + 0.03,
            "dense mix must firm embouchure_comod: {} vs {}",
            settled_dense.embouchure_comod,
            settled_solo.embouchure_comod
        );
        assert!(
            settled_dense.formant_comod > settled_solo.formant_comod + 0.03,
            "dense mix must push formant_comod forward: {} vs {}",
            settled_dense.formant_comod,
            settled_solo.formant_comod
        );
        assert!(
            settled_dense.subtone_comod < settled_solo.subtone_comod - 0.04,
            "dense mix must trim subtone_comod: {} vs {}",
            settled_dense.subtone_comod,
            settled_solo.subtone_comod
        );
        assert!(
            settled_dense.centroid_mod > settled_solo.centroid_mod + 0.02,
            "dense mix must raise projection centroid_mod: {} vs {}",
            settled_dense.centroid_mod,
            settled_solo.centroid_mod
        );

        // All fields remain inside documented physical bounds
        assert!((-0.18..=0.18).contains(&settled_dense.bow_pos_comod));
        assert!((-0.18..=0.18).contains(&settled_dense.bow_pressure_comod));
        assert!((-0.20..=0.20).contains(&settled_dense.embouchure_comod));
        assert!((-0.25..=0.25).contains(&settled_dense.formant_comod));
        assert!((-0.25..=0.25).contains(&settled_dense.subtone_comod));

        // Manual mode MUST keep every technique shift at exact 0.0 even when mix_density == 0.85
        let mut ps_manual = PlayerState::new(2027);
        ps_manual.mode = ExpressionMode::Manual;
        ps_manual.set_mix_density(0.85);
        ps_manual.note_on(64, 0.8, true);
        for _ in 0..80 {
            let fm = ps_manual.step(0.005, true, 0.7, 0.7);
            assert_eq!(fm.bow_pos_comod, 0.0);
            assert_eq!(fm.bow_pressure_comod, 0.0);
            assert_eq!(fm.embouchure_comod, 0.0);
            assert_eq!(fm.formant_comod, 0.0);
            assert_eq!(fm.subtone_comod, 0.0);
            assert_eq!(fm.centroid_mod, 0.0);
        }
        assert_eq!(ps_manual.mix_context(), MixContext::default());
    }

    #[test]
    fn cross_voice_coupler_vibrato_antilock_reduces_coherence_below_0_35() {
        // Two identical players starting strictly in-phase with identical seed & rate
        let mut coupled = [PlayerState::new(42), PlayerState::new(42)];
        let mut uncoupled = [PlayerState::new(42), PlayerState::new(42)];
        for i in 0..2 {
            coupled[i].set_cross_coupling(1.0);
            coupled[i].note_on(69, 0.85, false);
            uncoupled[i].set_cross_coupling(0.0);
            uncoupled[i].note_on(69, 0.85, false);
        }

        let sounding = [true, true];
        let mut sum_r_coupled = 0.0_f64;
        let mut sum_r_uncoupled = 0.0_f64;
        let mut bloom_samples = 0usize;

        // Run 3.0 seconds (600 ticks of 5 ms); measure coherence over active bloom (t >= 0.6 s)
        for tick in 0..600 {
            let ctx_c = CrossVoiceCoupler::build_context_from_players(&coupled, &sounding);
            let ctx_u = CrossVoiceCoupler::build_context_from_players(&uncoupled, &sounding);
            for i in 0..2 {
                let _ = coupled[i].step_coupled(0.005, true, 0.5, 0.7, i, &ctx_c);
                let _ = uncoupled[i].step_coupled(0.005, true, 0.5, 0.7, i, &ctx_u);
            }
            if tick >= 120 {
                let d_c = coupled[0].vibrato_phase_rad() - coupled[1].vibrato_phase_rad();
                let d_u = uncoupled[0].vibrato_phase_rad() - uncoupled[1].vibrato_phase_rad();
                sum_r_coupled += (0.5 * d_c).cos().abs();
                sum_r_uncoupled += (0.5 * d_u).cos().abs();
                bloom_samples += 1;
            }
        }

        let mean_coh_coupled = sum_r_coupled / bloom_samples as f64;
        let mean_coh_uncoupled = sum_r_uncoupled / bloom_samples as f64;
        assert!(
            mean_coh_uncoupled > 0.99,
            "identical uncoupled vibratos should stay in-phase locked, got {mean_coh_uncoupled}"
        );
        assert!(
            mean_coh_coupled < 0.35,
            "CrossVoiceCoupler must anti-lock in-phase vibratos (< 0.35 coherence), got {mean_coh_coupled}"
        );
    }

    #[test]
    fn cross_voice_coupler_staggers_bow_reversals_across_4_section_players() {
        let mut coupled = [
            PlayerState::new(101),
            PlayerState::new(101),
            PlayerState::new(101),
            PlayerState::new(101),
        ];
        let mut uncoupled = [
            PlayerState::new(101),
            PlayerState::new(101),
            PlayerState::new(101),
            PlayerState::new(101),
        ];
        for i in 0..4 {
            coupled[i].set_cross_coupling(1.0);
            coupled[i].note_on(67, 0.75, false);
            uncoupled[i].set_cross_coupling(0.0);
            uncoupled[i].note_on(67, 0.75, false);
        }

        let sounding = [true; 4];
        let mut min_rms_coupled = f64::INFINITY;
        let mut min_rms_uncoupled = f64::INFINITY;
        let mut max_simul_coupled = 0usize;
        let mut reversals_seen = [0usize; 4];
        let mut prev_coasting = [false; 4];

        // 4.0 seconds of continuous sustain bowing at 0.7 lengths/sec
        for _ in 0..800 {
            let mut ctx_c = CrossVoiceCoupler::build_context_from_players(&coupled, &sounding);
            let ctx_u = CrossVoiceCoupler::build_context_from_players(&uncoupled, &sounding);

            let mut sq_c = 0.0_f64;
            let mut sq_u = 0.0_f64;
            let mut simul_c = 0usize;

            for i in 0..4 {
                let was_rev = coupled[i].is_reversing_or_breathing();
                let fc = coupled[i].step_coupled(0.005, true, 0.7, 0.7, i, &ctx_c);
                let now_rev = coupled[i].is_reversing_or_breathing();
                if !was_rev && now_rev {
                    ctx_c.active_breaths_or_reversals =
                        ctx_c.active_breaths_or_reversals.saturating_add(1);
                } else if was_rev && !now_rev {
                    ctx_c.active_breaths_or_reversals =
                        ctx_c.active_breaths_or_reversals.saturating_sub(1);
                }
                if now_rev {
                    simul_c += 1;
                    if !prev_coasting[i] {
                        reversals_seen[i] += 1;
                    }
                }
                prev_coasting[i] = now_rev;
                sq_c += fc.coast_gain * fc.coast_gain;

                let fu = uncoupled[i].step_coupled(0.005, true, 0.7, 0.7, i, &ctx_u);
                sq_u += fu.coast_gain * fu.coast_gain;
            }

            min_rms_coupled = min_rms_coupled.min((sq_c / 4.0).sqrt());
            min_rms_uncoupled = min_rms_uncoupled.min((sq_u / 4.0).sqrt());
            max_simul_coupled = max_simul_coupled.max(simul_c);
        }

        // Every player must still execute natural bow reversals across the 4-second chord
        for (i, &cnt) in reversals_seen.iter().enumerate() {
            assert!(
                cnt >= 2,
                "player {i} should execute >= 2 bow reversals in 4 s, got {cnt}"
            );
        }
        // Uncoupled section dips dramatically together; coupled section stays smooth!
        assert!(
            min_rms_uncoupled < 0.45,
            "uncoupled synchronized bows should dip together (< 0.45 RMS), got {min_rms_uncoupled}"
        );
        assert!(
            min_rms_coupled > 0.78,
            "coupled staggered section RMS must stay high (> 0.78), got {min_rms_coupled}"
        );
        assert!(
            max_simul_coupled <= 1,
            "at most 1 of 4 section players should coast at once, got {max_simul_coupled}"
        );
    }

    #[test]
    fn cross_voice_coupler_bass_rooted_ji_gravity_and_fast_passage_guard() {
        let coupler = CrossVoiceCoupler::new(1.0);
        let ctx = EnsembleContext {
            active_count: 3,
            bass_midi: Some(60), // C4 root
            bass_cents: 0.0,
            avg_vibrato_phase_sin: 0.0,
            avg_vibrato_phase_cos: 0.0,
            active_breaths_or_reversals: 0,
        };

        // Fast passage (<= 120 ms): strictly 0.0 cents (no pitch glitch!)
        assert_eq!(coupler.ji_gravity_cents(64, 0.050, 0.0, &ctx), 0.0);
        assert_eq!(coupler.ji_gravity_cents(64, 0.120, 0.0, &ctx), 0.0);

        // Bass voice itself -> 0.0 cents
        assert_eq!(coupler.ji_gravity_cents(60, 1.0, 0.0, &ctx), 0.0);

        // Sustained Major 3rd (E4 over C4) pulls toward pure 5:4 (-13.686 cents)
        let m3_pull = coupler.ji_gravity_cents(64, 1.2, 0.0, &ctx);
        assert!(
            (m3_pull - (-13.686_286)).abs() < 0.25,
            "major 3rd must converge to pure 5:4 (-13.69c), got {m3_pull}"
        );

        // Sustained Perfect 5th (G4 over C4) pulls toward pure 3:2 (+1.955 cents)
        let p5_pull = coupler.ji_gravity_cents(67, 1.2, 0.0, &ctx);
        assert!(
            (p5_pull - 1.955_001).abs() < 0.15,
            "perfect 5th must converge to pure 3:2 (+1.96c), got {p5_pull}"
        );

        // Verify end-to-end inside PlayerState::step_coupled on a sustained C-E dyad
        let mut bass = PlayerState::new(300);
        let mut third = PlayerState::new(301);
        bass.set_cross_coupling(1.0);
        third.set_cross_coupling(1.0);
        bass.note_on(60, 0.8, false);
        third.note_on(64, 0.8, false);

        let sounding = [true, true];
        let mut third_frame = third.step(0.0, true, 0.5, 0.7);
        for tick in 0..240 {
            // 240 * 5 ms = 1.2 s
            let mut b = EnsembleContextBuilder::new();
            b.push(bass.active_midi_note(), 0.0, bass.vibrato_phase_rad(), bass.is_reversing_or_breathing());
            b.push(third.active_midi_note(), 0.0, third.vibrato_phase_rad(), third.is_reversing_or_breathing());
            let live_ctx = b.finish();
            let _ = bass.step_coupled(0.005, true, 0.5, 0.7, 0, &live_ctx);
            third_frame = third.step_coupled(0.005, true, 0.5, 0.7, 1, &live_ctx);
            if tick == 15 {
                // At 80 ms (< 120 ms), JI has not kicked in yet; intonation is only onset settle
                let mut solo_third = PlayerState::new(301);
                solo_third.note_on(64, 0.8, false);
                let mut sf = solo_third.step(0.0, true, 0.5, 0.7);
                for _ in 0..=15 {
                    sf = solo_third.step(0.005, true, 0.5, 0.7);
                }
                assert!(
                    (third_frame.intonation_cents - sf.intonation_cents).abs() < 1e-9,
                    "fast passage (< 120 ms) must not apply JI pull: {} vs {}",
                    third_frame.intonation_cents,
                    sf.intonation_cents
                );
            }
            let _ = sounding;
        }
        assert!(
            (third_frame.intonation_cents - (-13.686_286)).abs() < 1.0,
            "sustained PlayerState major 3rd must settle near -13.7c, got {}",
            third_frame.intonation_cents
        );
    }

    #[test]
    fn finger_roll_scales_vibrato_with_position_and_suppresses_open_strings() {
        let violin_open = [55u8, 62, 69, 76];
        let cello_open = [36u8, 43, 50, 57];

        // 1. Open strings on violin and cello cleanly suppress fingertip roll vibrato
        for &open_note in &violin_open {
            let mut v = VibratoBloom::new(77);
            v.note_on(0.85, 0.85);
            v.set_finger_roll(open_note, violin_open, true);
            assert_eq!(v.finger_roll_scale(), 0.0);
            for _ in 0..120 {
                let (cents, cm) = v.step(0.01);
                assert_eq!(cents, 0.0, "open violin MIDI {open_note} must suppress vibrato");
                assert_eq!(cm, 0.0);
            }
        }
        for &open_note in &cello_open {
            let mut v = VibratoBloom::new(77);
            v.note_on(0.85, 0.85);
            v.set_finger_roll(open_note, cello_open, true);
            assert_eq!(v.finger_roll_scale(), 0.0);
            for _ in 0..120 {
                let (cents, _) = v.step(0.01);
                assert_eq!(cents, 0.0, "open cello MIDI {open_note} must suppress vibrato");
            }
        }

        // 2. Stopped high-position note has wider vibrato than low-position note (Δf/f ∝ -ΔL/L)
        let mut v_low = VibratoBloom::new(42);
        let mut v_hi = VibratoBloom::new(42);
        v_low.note_on(0.8, 0.8);
        v_hi.note_on(0.8, 0.8);
        v_low.set_finger_roll(57, violin_open, false); // A3 (2 semis above open G3)
        v_hi.set_finger_roll(88, violin_open, false);  // E6 (12 semis above open E5)
        assert!(
            v_hi.finger_roll_scale() > v_low.finger_roll_scale() + 0.12,
            "high neck position must scale wider: hi={} vs low={}",
            v_hi.finger_roll_scale(),
            v_low.finger_roll_scale()
        );
        let mut peak_low = 0.0_f64;
        let mut peak_hi = 0.0_f64;
        for _ in 0..150 {
            peak_low = peak_low.max(v_low.step(0.01).0.abs());
            peak_hi = peak_hi.max(v_hi.step(0.01).0.abs());
        }
        assert!(peak_hi > peak_low * 1.12, "high-position vibrato must exceed low-position: {peak_hi:.2}c vs {peak_low:.2}c");
    }
}
