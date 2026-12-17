//! Three-Axis Ensemble Humanization ("Human Touch").
//!
//! Generates deterministic, zero-allocation per-player micro-variations across:
//! 1. **Timing**: Onset stagger in `[0, max_time_ms]` (`0–16 ms` Strings, `0–10 ms` Brass).
//! 2. **Pitch**: Static note-on detune (`±5 cents` nominal) + continuous slow
//!    Ornstein-Uhlenbeck intonation wander so unison sections never phase-lock.
//! 3. **Dynamics & Timbre**: Per-player gain trim (`±1.5 dB`), vibrato rate
//!    decorrelation (`±8%`), and randomized initial vibrato phase.

use crate::player_state::{CrossVoiceCoupler, EnsembleContext};

/// Per-player humanized note-on parameters.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct HumanizedNote {
    /// Onset delay in milliseconds (`0.0 ..= max_time_ms`).
    pub onset_delay_ms: f32,
    /// Static pitch offset in cents (`-10.0 ..= +10.0`).
    pub pitch_offset_cents: f32,
    /// Linear gain multiplier corresponding to `±1.5 dB` dynamic variance.
    pub gain_scale: f32,
    /// Deterministic per-player vibrato rate in Hz (`4.8 ..= 6.2`).
    pub vibrato_rate_hz: f32,
    /// Multiplicative vibrato rate factor (`vibrato_rate_hz / 5.5`).
    pub vibrato_rate_scale: f32,
    /// Initial vibrato LFO phase in radians (`0 .. 2π`).
    pub vibrato_phase_rad: f32,
    /// Deterministic per-player body/timbre spectral tilt (`-1.0 ..= +1.0`).
    pub timbre_tilt: f32,
    /// Current bow-stroke / lung-pressure phase in radians (`0 .. 2π`).
    pub bow_lung_phase_rad: f32,
}

/// Fast, deterministic XorShift64* PRNG (zero external crates).
#[derive(Debug, Clone)]
struct FastRng {
    state: u64,
}

impl FastRng {
    fn new(seed: u64) -> Self {
        Self {
            state: if seed == 0 { 0x9E37_79B9_7F4A_7C15 } else { seed },
        }
    }

    fn next_u64(&mut self) -> u64 {
        let mut x = self.state;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.state = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    /// Uniform float in `[0.0, 1.0)`.
    fn next_f32(&mut self) -> f32 {
        ((self.next_u64() >> 40) as f32) * (1.0 / 16_777_216.0)
    }

    /// Approximate standard normal N(0, 1) via sum of 4 uniforms (Irwin-Hall, bounded to `[-3.46, +3.46]`).
    fn next_normal(&mut self) -> f32 {
        let s = self.next_f32() + self.next_f32() + self.next_f32() + self.next_f32();
        (s - 2.0) * 1.732_050_8 // variance = 4 * (1/12) = 1/3 -> * sqrt(3) = std 1.0
    }
}

/// Per-player continuous pitch wander, vibrato, timbre tilt, and bow/lung phase state.
#[derive(Debug, Clone, Copy)]
struct PlayerWander {
    pitch_cents: f32,
    vibrato_rate_hz: f32,
    vibrato_rate_scale: f32,
    vibrato_phase_rad: f32,
    timbre_tilt: f32,
    bow_lung_phase_rad: f32,
    bow_lung_rate_hz: f32,
    bow_coast_timer: f32,
    bow_coast_duration: f32,
}

/// Three-axis ensemble humanizer supporting up to 16 virtual players.
#[derive(Debug, Clone)]
pub struct EnsembleHumanizer {
    /// Timing humanization amount in `[0.0, 1.0]` (default `0.50`).
    pub human_time: f32,
    /// Pitch humanization amount in `[0.0, 1.0]` (default `0.50`).
    pub human_pitch: f32,
    /// Dynamic/timbral humanization amount in `[0.0, 1.0]` (default `0.50`).
    pub human_dynamics: f32,
    /// Just-intonation harmonic gravity on sustained chords in `[0.0, 1.0]` (default `0.65`).
    pub harmonic_gravity: f32,
    /// Maximum onset stagger at `human_time = 1.0` (`16.0 ms` Strings, `10.0 ms` Brass).
    pub max_time_ms: f32,
    /// Nominal per-player pitch clamp at `human_pitch = 0.5` (`5.0 cents`; up to `10.0` at `1.0`).
    pub max_pitch_cents: f32,
    /// Maximum dynamic variance in dB at `human_dynamics = 1.0` (`1.5 dB`).
    pub max_dynamics_db: f32,
    rng: FastRng,
    wander: Vec<PlayerWander>,
}

impl EnsembleHumanizer {
    pub fn new(num_players: usize, max_time_ms: f32, seed: u64) -> Self {
        let mut rng = FastRng::new(seed);
        let mut wander = Vec::with_capacity(num_players);
        for i in 0..num_players {
            // Stratified + jittered vibrato rate across 4.8..6.2 Hz so unison players never phase-lock
            let base_u = ((i as f32 * 0.618_034) + 0.17).fract();
            let jitter = (rng.next_f32() - 0.5) * 0.14;
            let u_vib = (base_u + jitter).clamp(0.0, 1.0);
            let vibrato_rate_hz = 4.8 + 1.4 * u_vib;
            let vibrato_rate_scale = vibrato_rate_hz / 5.5;
            let vibrato_phase_rad = rng.next_f32() * core::f32::consts::TAU;

            // Deterministic per-player body/timbre tilt in [-1.0, +1.0]
            let base_tilt = ((i as f32 * 0.381_966 + 0.25).fract() * 2.0 - 1.0) * 0.75;
            let tilt_jitter = (rng.next_f32() * 2.0 - 1.0) * 0.25;
            let timbre_tilt = (base_tilt + tilt_jitter).clamp(-1.0, 1.0);

            // Deterministic per-player bow/lung phase & slow organic cycle (0.35..0.65 Hz)
            let bow_lung_phase_rad = rng.next_f32() * core::f32::consts::TAU;
            let bow_lung_rate_hz = 0.35 + 0.30 * rng.next_f32();

            wander.push(PlayerWander {
                pitch_cents: 0.0,
                vibrato_rate_hz,
                vibrato_rate_scale,
                vibrato_phase_rad,
                timbre_tilt,
                bow_lung_phase_rad,
                bow_lung_rate_hz,
                bow_coast_timer: 0.0,
                bow_coast_duration: 0.018,
            });
        }
        Self {
            human_time: 0.5,
            human_pitch: 0.5,
            human_dynamics: 0.5,
            harmonic_gravity: 0.65,
            max_time_ms: max_time_ms.clamp(0.0, 40.0),
            max_pitch_cents: 10.0,
            max_dynamics_db: 1.5,
            rng,
            wander,
        }
    }

    /// Generate humanized onset timing, static pitch detune, dynamic trim, and vibrato/timbre
    /// decorrelation for `player_id` on a new note trigger (neutral velocity/articulation context).
    pub fn sample_note(&mut self, player_id: usize) -> HumanizedNote {
        self.sample_note_dynamic(player_id, 64, false, 200.0)
    }

    /// Generate humanized parameters with dynamic micro-timing:
    /// tighter onset scatter on sharp staccatos / high velocity, looser human spread on
    /// lush legato / low velocity.
    pub fn sample_note_dynamic(
        &mut self,
        player_id: usize,
        velocity: u8,
        is_legato: bool,
        attack_ms: f32,
    ) -> HumanizedNote {
        let ht = self.human_time.clamp(0.0, 1.0);
        let hp = self.human_pitch.clamp(0.0, 1.0);
        let hd = self.human_dynamics.clamp(0.0, 1.0);

        // 1. Dynamic micro-timing: half-normal / triangular in [0, max_time_ms]
        let v_norm = (velocity as f32 / 127.0).clamp(0.0, 1.0);
        let atk_norm = ((attack_ms - 55.0) / (450.0 - 55.0)).clamp(0.0, 1.0);
        let spread_scale = if is_legato {
            // Lush legato: looser human spread, especially at lower velocities
            (0.85 + 0.45 * (1.0 - v_norm)).clamp(0.75, 1.35)
        } else {
            // Sharp staccatos / high velocity -> tighter onset scatter; soft swells -> looser
            (0.35 + 0.55 * atk_norm + 0.35 * (1.0 - v_norm)).clamp(0.30, 1.25)
        };
        let u_t = 0.5 * (self.rng.next_f32() + self.rng.next_f32());
        let onset_delay_ms = (u_t * self.max_time_ms * ht * spread_scale).clamp(0.0, self.max_time_ms);

        // 2. Pitch detune: Gaussian with std = 0.5 * max_pitch_cents * hp, clamped to +/- max_pitch_cents * hp
        let pitch_limit = self.max_pitch_cents * hp;
        let pitch_offset_cents = if pitch_limit <= 1e-6 {
            0.0
        } else {
            (self.rng.next_normal() * 0.5 * pitch_limit).clamp(-pitch_limit, pitch_limit)
        };

        // 3. Dynamic variance (+/- max_dynamics_db * hd)
        let db_off = (self.rng.next_f32() * 2.0 - 1.0) * self.max_dynamics_db * hd;
        let gain_scale = 10.0_f32.powf(db_off / 20.0);

        // 4. Per-player vibrato, timbre tilt & bow/lung phase decorrelation
        let (vibrato_rate_hz, vibrato_rate_scale, vibrato_phase_rad, timbre_tilt, bow_lung_phase_rad) =
            if let Some(w) = self.wander.get(player_id) {
                (
                    w.vibrato_rate_hz,
                    w.vibrato_rate_scale,
                    w.vibrato_phase_rad,
                    w.timbre_tilt * hd,
                    w.bow_lung_phase_rad,
                )
            } else {
                (
                    5.5,
                    1.0,
                    self.rng.next_f32() * core::f32::consts::TAU,
                    0.0,
                    0.0,
                )
            };

        HumanizedNote {
            onset_delay_ms,
            pitch_offset_cents,
            gain_scale,
            vibrato_rate_hz,
            vibrato_rate_scale,
            vibrato_phase_rad,
            timbre_tilt,
            bow_lung_phase_rad,
        }
    }

    /// Per-player vibrato rate in Hz (`4.8 ..= 6.2`).
    pub fn player_vibrato_rate_hz(&self, player_id: usize) -> f32 {
        self.wander.get(player_id).map_or(5.5, |w| w.vibrato_rate_hz)
    }

    /// Per-player body/timbre spectral tilt (`-1.0 ..= +1.0`), scaled by `human_dynamics`.
    pub fn player_timbre_tilt(&self, player_id: usize) -> f32 {
        let hd = self.human_dynamics.clamp(0.0, 1.0);
        self.wander.get(player_id).map_or(0.0, |w| w.timbre_tilt * hd)
    }

    /// Per-player bow/lung phase in radians (`0 .. 2π`).
    pub fn player_bow_lung_phase_rad(&self, player_id: usize) -> f32 {
        self.wander.get(player_id).map_or(0.0, |w| w.bow_lung_phase_rad)
    }

    /// Per-player vibrato phase in radians (`0 .. 2π`).
    pub fn player_vibrato_phase_rad(&self, player_id: usize) -> f32 {
        self.wander.get(player_id).map_or(0.0, |w| w.vibrato_phase_rad)
    }

    /// Sets per-player vibrato phase in radians (wrapped to `0 .. 2π`).
    pub fn set_player_vibrato_phase_rad(&mut self, player_id: usize, phase_rad: f32) {
        if let Some(w) = self.wander.get_mut(player_id) {
            let p = if phase_rad.is_finite() { phase_rad } else { 0.0 };
            w.vibrato_phase_rad = p.rem_euclid(core::f32::consts::TAU);
        }
    }

    /// Sets per-player base vibrato rate in Hz (clamped to `3.5 ..= 7.8`).
    pub fn set_player_vibrato_rate_hz(&mut self, player_id: usize, rate_hz: f32) {
        if let Some(w) = self.wander.get_mut(player_id) {
            let r = if rate_hz.is_finite() { rate_hz } else { 5.5 }.clamp(3.5, 7.8);
            w.vibrato_rate_hz = r;
            w.vibrato_rate_scale = r / 5.5;
        }
    }

    /// Sets per-player bow/lung phase in radians (wrapped to `0 .. 2π`).
    pub fn set_player_bow_lung_phase_rad(&mut self, player_id: usize, phase_rad: f32) {
        if let Some(w) = self.wander.get_mut(player_id) {
            let p = if phase_rad.is_finite() { phase_rad } else { 0.0 };
            w.bow_lung_phase_rad = p.rem_euclid(core::f32::consts::TAU);
        }
    }

    /// Sets per-player bow/lung cycle rate in Hz (clamped to `0.15 ..= 1.5`).
    pub fn set_player_bow_lung_rate_hz(&mut self, player_id: usize, rate_hz: f32) {
        if let Some(w) = self.wander.get_mut(player_id) {
            let r = if rate_hz.is_finite() { rate_hz } else { 0.5 }.clamp(0.15, 1.5);
            w.bow_lung_rate_hz = r;
        }
    }

    /// Returns `true` while `player_id` is executing a bow-change / catch-breath coast.
    pub fn is_player_reversing(&self, player_id: usize) -> bool {
        self.wander
            .get(player_id)
            .is_some_and(|w| w.bow_coast_timer > 0.0)
    }

    /// Advance per-player vibrato LFO and bow/lung phase over `dt_sec`, returning
    /// `(vibrato_cents, bow_lung_gain_scale)`.
    pub fn step_vibrato_and_bow(
        &mut self,
        player_id: usize,
        dt_sec: f32,
        macro_vib_depth: f32,
    ) -> (f32, f32) {
        let Some(w) = self.wander.get_mut(player_id) else {
            return (0.0, 1.0);
        };
        let dt = dt_sec.max(0.0);
        w.vibrato_phase_rad =
            (w.vibrato_phase_rad + core::f32::consts::TAU * w.vibrato_rate_hz * dt)
                .rem_euclid(core::f32::consts::TAU);
        w.bow_lung_phase_rad =
            (w.bow_lung_phase_rad + core::f32::consts::TAU * w.bow_lung_rate_hz * dt)
                .rem_euclid(core::f32::consts::TAU);

        let hp = self.human_pitch.clamp(0.0, 1.0);
        let hd = self.human_dynamics.clamp(0.0, 1.0);
        let vib_depth_cents = macro_vib_depth.clamp(0.0, 1.0) * 18.0 + hp * 1.5;
        let vib_cents = vib_depth_cents * w.vibrato_phase_rad.sin();
        let bow_gain = 1.0 + 0.035 * hd * w.bow_lung_phase_rad.sin();
        (vib_cents, bow_gain)
    }

    /// Advance per-player vibrato LFO and bow/lung phase over `dt_sec` with performer-level
    /// [`CrossVoiceCoupler`] anti-locking and bow-reversal staggering (Moonshot 13).
    ///
    /// Exact bit-identical to [`Self::step_vibrato_and_bow`] when `coupler.cross_coupling == 0.0`
    /// or `ctx.active_count < 2`.
    pub fn step_vibrato_and_bow_coupled(
        &mut self,
        player_id: usize,
        dt_sec: f32,
        macro_vib_depth: f32,
        coupler: &CrossVoiceCoupler,
        ctx: &EnsembleContext,
    ) -> (f32, f32) {
        if coupler.cross_coupling <= 0.0 || ctx.active_count < 2 {
            return self.step_vibrato_and_bow(player_id, dt_sec, macro_vib_depth);
        }
        let Some(w) = self.wander.get_mut(player_id) else {
            return (0.0, 1.0);
        };
        let dt = dt_sec.max(0.0);

        // 1. Vibrato phase anti-locking: repel oscillator rate away from ensemble mean vector
        let nudge_hz =
            coupler.vibrato_rate_nudge_hz(player_id, w.vibrato_phase_rad as f64, ctx) as f32;
        let eff_vib_rate = (w.vibrato_rate_hz + nudge_hz).clamp(3.5, 7.8);
        w.vibrato_phase_rad =
            (w.vibrato_phase_rad + core::f32::consts::TAU * eff_vib_rate * dt)
                .rem_euclid(core::f32::consts::TAU);

        // 2. Breath & bow-change staggering: spread turnaround phases across the 2π cycle
        //    and defer reversal while another section member is currently coasting.
        let other_reversals = ctx
            .active_breaths_or_reversals
            .saturating_sub(if w.bow_coast_timer > 0.0 { 1 } else { 0 });
        let (_, hi_turn, speed_scale) =
            coupler.bow_reversal_bounds(player_id, w.bow_coast_timer > 0.0, ctx);
        let norm_slot = ((0.96 - hi_turn as f32) / 0.22).clamp(0.0, 1.0);
        let turn_rad = (0.35 * core::f32::consts::PI + norm_slot * 1.45 * core::f32::consts::PI)
            .clamp(0.25 * core::f32::consts::PI, 1.90 * core::f32::consts::PI);

        let coast_gain = if w.bow_coast_timer > 0.0 {
            w.bow_coast_timer = (w.bow_coast_timer - dt).max(0.0);
            let t = (w.bow_coast_timer / w.bow_coast_duration.max(1e-4)).clamp(0.0, 1.0);
            let arch = (core::f32::consts::PI * t).sin();
            1.0 - 0.65 * arch
        } else {
            let prev = w.bow_lung_phase_rad;
            let next =
                prev + core::f32::consts::TAU * w.bow_lung_rate_hz * (speed_scale as f32) * dt;
            let crossed = prev < turn_rad && next >= turn_rad;
            if crossed && other_reversals == 0 {
                w.bow_coast_duration = 0.018;
                w.bow_coast_timer = 0.018;
                w.bow_lung_phase_rad = next.rem_euclid(core::f32::consts::TAU);
            } else if crossed && other_reversals > 0 {
                // Extend current stroke momentarily until section-mate finishes coasting
                w.bow_lung_phase_rad = (turn_rad - 1e-4).max(0.0);
            } else {
                w.bow_lung_phase_rad = next.rem_euclid(core::f32::consts::TAU);
            }
            if w.bow_coast_timer > 0.0 {
                let t = (w.bow_coast_timer / w.bow_coast_duration).clamp(0.0, 1.0);
                let arch = (core::f32::consts::PI * t).sin();
                1.0 - 0.65 * arch
            } else {
                1.0
            }
        };

        let hp = self.human_pitch.clamp(0.0, 1.0);
        let hd = self.human_dynamics.clamp(0.0, 1.0);
        let vib_depth_cents = macro_vib_depth.clamp(0.0, 1.0) * 18.0 + hp * 1.5;
        let vib_cents = vib_depth_cents * w.vibrato_phase_rad.sin();
        let bow_gain = (1.0 + 0.035 * hd * w.bow_lung_phase_rad.sin()) * coast_gain;
        (vib_cents, bow_gain)
    }

    /// Compute Just-Intonation chord pull (in cents) for a voice at `midi_pitch`
    /// relative to the lowest sounding voice `bass_pitch` (`bass_cents` detune).
    /// Gently pulls thirds, fifths, and octaves toward beatless JI intervals when
    /// `harmonic_gravity` and `human_pitch` are active on sustained multi-voice harmonies.
    pub fn compute_ji_pull_cents(
        &self,
        midi_pitch: u8,
        bass_pitch: u8,
        bass_cents: f32,
        player_cents: f32,
        chord_hold_sec: f32,
    ) -> f32 {
        let hp = self.human_pitch.clamp(0.0, 1.0);
        let grav = self.harmonic_gravity.clamp(0.0, 1.0);
        if hp <= 1e-6 || grav <= 1e-6 || midi_pitch <= bass_pitch {
            return 0.0;
        }
        let sustain_env = 1.0 - (-chord_hold_sec.max(0.0) / 0.18).exp();
        let strength = hp * grav * sustain_env;
        if strength <= 1e-6 {
            return 0.0;
        }
        let interval = (midi_pitch as i32 - bass_pitch as i32).rem_euclid(12);
        let ji_offset = match interval {
            0 => Some(0.0_f32),     // Octave (2:1)
            3 => Some(15.6413_f32), // Minor 3rd (6:5)
            4 => Some(-13.6863_f32),// Major 3rd (5:4)
            5 => Some(-1.9550_f32), // Perfect 4th (4:3)
            7 => Some(1.9550_f32),  // Perfect 5th (3:2)
            8 => Some(13.6863_f32), // Minor 6th (8:5)
            9 => Some(-15.6413_f32),// Major 6th (5:3)
            _ => None,
        };
        match ji_offset {
            Some(off) => {
                let target_cents = bass_cents + off;
                (target_cents - player_cents) * (0.80 * strength)
            }
            None => 0.0,
        }
    }

    /// Advance continuous Ornstein-Uhlenbeck pitch wander for all players over `dt_sec`
    /// and return `player_id`'s current wander offset in cents.
    pub fn step_pitch_wander(&mut self, player_id: usize, dt_sec: f32) -> f32 {
        let hp = self.human_pitch.clamp(0.0, 1.0);
        if player_id >= self.wander.len() || hp <= 1e-6 {
            return 0.0;
        }
        let tau = 1.8_f32; // slow 1.8s natural intonation drift
        let sigma = 1.4_f32 * hp;
        let decay = (-dt_sec / tau).exp();
        let noise_scale = sigma * (1.0 - decay * decay).max(0.0).sqrt();
        let z = self.rng.next_normal();
        let w = &mut self.wander[player_id];
        let limit = 0.5 * self.max_pitch_cents * hp;
        w.pitch_cents = (w.pitch_cents * decay + noise_scale * z).clamp(-limit, limit);
        w.pitch_cents
    }

    pub fn reset(&mut self) {
        for w in &mut self.wander {
            w.pitch_cents = 0.0;
            w.bow_coast_timer = 0.0;
        }
    }
}
