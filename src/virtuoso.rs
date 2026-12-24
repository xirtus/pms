//! Real-time biomechanical virtuoso performer & MIDI hygiene layer.
//!
//! Zero-dependency, zero-allocation-in-hot-path pure-Rust port of the verified
//! `tools/jepa_opt/phrase_hygiene.py` invariants coupled with a lightweight
//! biomechanical performer model (lung air reserve, embouchure / bow-arm
//! inertia, fatigue warmth drift, subtle breath-pressure micro-swell, and
//! rest catch-breath cues).
//!
//! All streaming entry points on [`VirtuosoEngine`] perform zero heap
//! allocations and never panic or emit `NaN`/`Inf` on untrusted inputs.

use std::f64::consts::TAU;

/// Minimum 14-bit MIDI pitch-bend value.
pub const PB_MIN: i32 = 0;
/// Maximum 14-bit MIDI pitch-bend value.
pub const PB_MAX: i32 = 16_383;
/// Center (zero-offset) 14-bit MIDI pitch-bend value.
pub const PB_CENTER: i32 = 8_192;

/// Physical & hygiene tuning parameters for an instrument archetype.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct VirtuosoProfile {
    /// Human-readable preset identifier.
    pub name: &'static str,
    /// Maximum intra-note pitch-bend slew per 10 ms frame (14-bit PB units).
    pub max_pb_slew_per_10ms: f64,
    /// Median-3 single-frame pitch-bend outlier rejection threshold (PB units).
    pub pb_spike_threshold: f64,
    /// Minimum plausible note duration / bounce interval in seconds.
    pub min_note_dur_s: f64,
    /// Note-boundary grace window preserving deliberate legato glides (seconds).
    pub boundary_grace_s: f64,
    /// Effective lung (or bow-stroke) reserve duration at nominal dynamic (seconds).
    pub lung_capacity_s: f64,
    /// Air reserve recovery rate during rests (fraction per second).
    pub breath_recovery_rate: f64,
    /// Reserve threshold below which a rest triggers `suggest_catch_breath`.
    pub breath_alert_threshold: f64,
    /// Phrase-level rubato timing depth (bounded fraction, e.g. `0.02..=0.08`).
    pub phrase_rubato_depth: f64,
    /// First-order time constant for embouchure / bow-arm inertia (seconds).
    pub embouchure_tau_s: f64,
    /// Smooth sustain time constant for expression slew limiting (seconds).
    pub expression_sustain_tau_s: f64,
    /// Crisp attack time constant for expression slew limiting (seconds).
    pub expression_attack_tau_s: f64,
    /// Breath-pressure micro-swell depth (bounded fraction around `1.0`).
    pub breath_swell_depth: f64,
    /// Breath-pressure micro-swell frequency (Hz).
    pub breath_swell_hz: f64,
}

impl VirtuosoProfile {
    /// Solo brass profile (trumpet, horn, trombone) matching verified hygiene limits.
    pub const fn brass_solo() -> Self {
        Self {
            name: "brass_solo",
            max_pb_slew_per_10ms: 380.0,
            pb_spike_threshold: 350.0,
            min_note_dur_s: 0.045,
            boundary_grace_s: 0.025,
            lung_capacity_s: 9.0,
            breath_recovery_rate: 1.45,
            breath_alert_threshold: 0.35,
            phrase_rubato_depth: 0.035,
            embouchure_tau_s: 0.140,
            expression_sustain_tau_s: 0.220,
            expression_attack_tau_s: 0.008,
            breath_swell_depth: 0.022,
            breath_swell_hz: 0.42,
        }
    }

    /// Intimate jazz flugelhorn profile matching the verified 15 s phrase fix.
    pub const fn flugelhorn_jazz() -> Self {
        Self {
            name: "flugelhorn_jazz",
            max_pb_slew_per_10ms: 380.0,
            pb_spike_threshold: 350.0,
            min_note_dur_s: 0.045,
            boundary_grace_s: 0.025,
            lung_capacity_s: 10.5,
            breath_recovery_rate: 1.35,
            breath_alert_threshold: 0.35,
            phrase_rubato_depth: 0.055,
            embouchure_tau_s: 0.180,
            expression_sustain_tau_s: 0.220,
            expression_attack_tau_s: 0.010,
            breath_swell_depth: 0.028,
            breath_swell_hz: 0.36,
        }
    }

    /// Solo woodwind reed profile (clarinet, sax, oboe).
    pub const fn reed_solo() -> Self {
        Self {
            name: "reed_solo",
            max_pb_slew_per_10ms: 340.0,
            pb_spike_threshold: 320.0,
            min_note_dur_s: 0.045,
            boundary_grace_s: 0.025,
            lung_capacity_s: 11.5,
            breath_recovery_rate: 1.30,
            breath_alert_threshold: 0.32,
            phrase_rubato_depth: 0.042,
            embouchure_tau_s: 0.120,
            expression_sustain_tau_s: 0.190,
            expression_attack_tau_s: 0.008,
            breath_swell_depth: 0.020,
            breath_swell_hz: 0.38,
        }
    }

    /// Solo bowed string profile (violin, viola, cello).
    pub const fn bowed_solo() -> Self {
        Self {
            name: "bowed_solo",
            max_pb_slew_per_10ms: 420.0,
            pb_spike_threshold: 380.0,
            min_note_dur_s: 0.045,
            boundary_grace_s: 0.030,
            lung_capacity_s: 14.0,
            breath_recovery_rate: 1.60,
            breath_alert_threshold: 0.28,
            phrase_rubato_depth: 0.048,
            embouchure_tau_s: 0.160,
            expression_sustain_tau_s: 0.175,
            expression_attack_tau_s: 0.012,
            breath_swell_depth: 0.018,
            breath_swell_hz: 0.30,
        }
    }

    /// Solo plucked string profile (guitar, harp, lute).
    pub const fn plucked_solo() -> Self {
        Self {
            name: "plucked_solo",
            max_pb_slew_per_10ms: 300.0,
            pb_spike_threshold: 300.0,
            min_note_dur_s: 0.045,
            boundary_grace_s: 0.020,
            lung_capacity_s: 18.0,
            breath_recovery_rate: 2.00,
            breath_alert_threshold: 0.20,
            phrase_rubato_depth: 0.030,
            embouchure_tau_s: 0.090,
            expression_sustain_tau_s: 0.140,
            expression_attack_tau_s: 0.005,
            breath_swell_depth: 0.010,
            breath_swell_hz: 0.25,
        }
    }

    /// Solo vocal profile.
    pub const fn vocal_solo() -> Self {
        Self {
            name: "vocal_solo",
            max_pb_slew_per_10ms: 360.0,
            pb_spike_threshold: 340.0,
            min_note_dur_s: 0.045,
            boundary_grace_s: 0.030,
            lung_capacity_s: 8.5,
            breath_recovery_rate: 1.40,
            breath_alert_threshold: 0.38,
            phrase_rubato_depth: 0.060,
            embouchure_tau_s: 0.150,
            expression_sustain_tau_s: 0.210,
            expression_attack_tau_s: 0.012,
            breath_swell_depth: 0.032,
            breath_swell_hz: 0.45,
        }
    }
}

impl Default for VirtuosoProfile {
    fn default() -> Self {
        Self::brass_solo()
    }
}

/// Output snapshot produced by [`VirtuosoEngine::tick_biomechanics`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct VirtuosoFrame {
    /// Current lung air (or bow-stroke) reserve in `[0.0, 1.0]`.
    pub air_reserve: f64,
    /// Smoothed embouchure / bow-arm effort inertia in `[0.0, 1.0]`.
    pub embouchure_effort: f64,
    /// Cumulative fatigue warmth drift in `[0.0, 1.0]`.
    pub fatigue_warmth: f64,
    /// Subtle breath-pressure micro-swell multiplier centered near `1.0`.
    pub breath_pressure_mod: f64,
    /// Phrase rubato timing factor bounded by `[-phrase_rubato_depth, +phrase_rubato_depth]`.
    pub rubato_offset: f64,
    /// `true` during a rest when air reserve has dipped below the profile alert threshold.
    pub suggest_catch_breath: bool,
}

impl Default for VirtuosoFrame {
    fn default() -> Self {
        Self {
            air_reserve: 1.0,
            embouchure_effort: 0.0,
            fatigue_warmth: 0.0,
            breath_pressure_mod: 1.0,
            rubato_offset: 0.0,
            suggest_catch_breath: false,
        }
    }
}

/// Real-time streaming biomechanical performer and MIDI hygiene engine.
///
/// All methods operate strictly on fixed-size inline state with zero heap
/// allocations and bounded, finite outputs.
#[derive(Clone, Copy, Debug)]
pub struct VirtuosoEngine {
    profile: VirtuosoProfile,
    // Pitch-bend despiker & slew state.
    pb_history: [i32; 2],
    pb_count: u8,
    pb_last_out: i32,
    pb_last_t_s: f64,
    pb_has_t: bool,
    pb_prev_in_note: bool,
    pb_note_start_t_s: f64,
    // Note-on micro-stutter / A-B-A bounce state.
    last_on_t_s: f64,
    last_on_note: u8,
    has_last_on: bool,
    prev_on_note: u8,
    has_prev_on: bool,
    last_off_t_s: f64,
    last_off_note: u8,
    has_last_off: bool,
    // Biomechanical state.
    air_reserve: f64,
    embouchure_effort: f64,
    fatigue_warmth: f64,
    swell_phase: f64,
    phrase_phase: f64,
    // Expression slew state.
    expr_state: f64,
    has_expr_state: bool,
}

impl VirtuosoEngine {
    /// Construct a new engine from the given [`VirtuosoProfile`].
    pub const fn new(profile: VirtuosoProfile) -> Self {
        Self {
            profile,
            pb_history: [PB_CENTER; 2],
            pb_count: 0,
            pb_last_out: PB_CENTER,
            pb_last_t_s: 0.0,
            pb_has_t: false,
            pb_prev_in_note: false,
            pb_note_start_t_s: 0.0,
            last_on_t_s: 0.0,
            last_on_note: 0,
            has_last_on: false,
            prev_on_note: 0,
            has_prev_on: false,
            last_off_t_s: 0.0,
            last_off_note: 0,
            has_last_off: false,
            air_reserve: 1.0,
            embouchure_effort: 0.0,
            fatigue_warmth: 0.0,
            swell_phase: 0.0,
            phrase_phase: 0.0,
            expr_state: 0.0,
            has_expr_state: false,
        }
    }

    /// Borrow the active profile.
    pub const fn profile(&self) -> &VirtuosoProfile {
        &self.profile
    }

    /// Reset all streaming history back to a fresh rested performer state.
    pub fn reset(&mut self) {
        *self = Self::new(self.profile);
    }

    /// Current lung air reserve in `[0.0, 1.0]`.
    pub const fn air_reserve(&self) -> f64 {
        self.air_reserve
    }

    /// Process a streaming pitch-bend sample with causal median-3 despiking and
    /// intra-note physical slew limiting.
    ///
    /// Deliberate note-boundary glides (`!in_note`, transition into a new note,
    /// or inside `[t_note_start, t_note_start + boundary_grace_s]`) pass through
    /// unclamped while still bounded to `[PB_MIN, PB_MAX]`.
    pub fn process_pitch_bend(&mut self, t_s: f64, pb: i32, in_note: bool) -> i32 {
        let clamped_pb = clamp_pb(pb);
        let t = sanitize_time(t_s, self.pb_last_t_s);

        let entering_note = in_note && !self.pb_prev_in_note;
        self.pb_prev_in_note = in_note;

        if !in_note || entering_note || !self.pb_has_t {
            if entering_note || !self.pb_has_t {
                self.pb_note_start_t_s = t;
            }
            self.pb_history = [clamped_pb, clamped_pb];
            self.pb_count = 1;
            self.pb_last_out = clamped_pb;
            self.pb_last_t_s = t;
            self.pb_has_t = true;
            return clamped_pb;
        }

        let in_grace = (t - self.pb_note_start_t_s) <= self.profile.boundary_grace_s.max(0.0);
        if in_grace {
            self.push_pb_history(clamped_pb);
            self.pb_last_out = clamped_pb;
            self.pb_last_t_s = t;
            return clamped_pb;
        }

        // Step 1: Causal median-3 outlier despiker when at least 2 prior samples exist.
        let mut candidate = clamped_pb;
        if self.pb_count >= 2 {
            let med = median3(self.pb_history[0], self.pb_history[1], clamped_pb);
            if (clamped_pb - med).abs() as f64 > self.profile.pb_spike_threshold.max(0.0) {
                candidate = med;
            }
        }

        // Step 2: Physical intra-note slew limiter.
        let dt_ms = (t - self.pb_last_t_s) * 1000.0;
        let max_step = pb_max_step(self.profile.max_pb_slew_per_10ms, dt_ms);
        let delta = candidate - self.pb_last_out;
        let out = if (delta.abs() as f64) > max_step {
            let step = max_step.floor() as i32;
            let signed_step = if delta > 0 { step } else { -step };
            clamp_pb(self.pb_last_out.saturating_add(signed_step))
        } else {
            candidate
        };

        self.push_pb_history(out);
        self.pb_last_out = out;
        self.pb_last_t_s = t;
        out
    }

    /// Gate a streaming note-on event, rejecting `< min_note_dur_s` same-pitch
    /// micro-stutters and A-B-A bounce triggers while preserving fast distinct
    /// passages.
    pub fn accept_note_on(&mut self, t_s: f64, note: u8, vel: u8) -> bool {
        let note = note.min(127);
        if !t_s.is_finite() || t_s < 0.0 || vel == 0 {
            return false;
        }
        let min_dur = self.profile.min_note_dur_s.max(0.0);

        if self.has_last_on {
            let dt_on = t_s - self.last_on_t_s;
            // Same-pitch micro-stutter retrigger.
            if note == self.last_on_note && dt_on < min_dur {
                return false;
            }
            // Same-pitch ultra-short off->on gap.
            if self.has_last_off
                && self.last_off_note == note
                && self.last_off_t_s >= self.last_on_t_s
                && (t_s - self.last_off_t_s) < min_dur
            {
                return false;
            }
            // A-B-A micro-bounce (previous A -> short B -> back to A).
            if self.has_prev_on
                && note == self.prev_on_note
                && self.last_on_note != note
                && dt_on < min_dur
            {
                return false;
            }

            self.prev_on_note = self.last_on_note;
            self.has_prev_on = true;
        }

        self.last_on_t_s = t_s;
        self.last_on_note = note;
        self.has_last_on = true;
        true
    }

    /// Inform the streaming stutter gate about a note-off event.
    pub fn register_note_off(&mut self, t_s: f64, note: u8) {
        if !t_s.is_finite() || t_s < 0.0 {
            return;
        }
        self.last_off_t_s = t_s;
        self.last_off_note = note.min(127);
        self.has_last_off = true;
    }

    /// Advance biomechanical state by `dt_s` seconds.
    ///
    /// Edge cases (`dt_s <= 0`, `NaN`, `Inf`, out-of-range `dynamic`) are
    /// sanitized safely with zero panics and strictly bounded outputs.
    pub fn tick_biomechanics(
        &mut self,
        dt_s: f64,
        active_note: bool,
        dynamic: f64,
    ) -> VirtuosoFrame {
        let dt = sanitize_dt(dt_s);
        let dyn_c = clamp_unit(dynamic, 0.0);

        // 1. Lung air (or bow-stroke) reserve.
        let capacity = self.profile.lung_capacity_s.max(0.25);
        let recovery = self.profile.breath_recovery_rate.max(0.0);
        if active_note {
            let drain_factor = 0.55 + 0.90 * dyn_c;
            self.air_reserve = (self.air_reserve - (dt * drain_factor) / capacity).clamp(0.0, 1.0);
        } else {
            self.air_reserve = (self.air_reserve + dt * recovery).clamp(0.0, 1.0);
        }

        // 2. Smooth embouchure / bow-arm inertia.
        let target_effort = if active_note {
            (0.25 + 0.75 * dyn_c).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let tau = self.profile.embouchure_tau_s.max(1e-4);
        let alpha = exp_alpha(dt, tau);
        self.embouchure_effort =
            (self.embouchure_effort + alpha * (target_effort - self.embouchure_effort))
                .clamp(0.0, 1.0);

        // 3. Fatigue warmth drift (slow accumulation during play, slow recovery in rest).
        if active_note {
            let fatigue_rate = (0.015 + 0.035 * dyn_c) / capacity.max(1.0);
            self.fatigue_warmth = (self.fatigue_warmth + dt * fatigue_rate).clamp(0.0, 1.0);
        } else {
            let recover_rate = 0.04;
            self.fatigue_warmth = (self.fatigue_warmth - dt * recover_rate).clamp(0.0, 1.0);
        }

        // 4. Subtle breath-pressure micro-swell & phrase rubato phase.
        let swell_hz = self.profile.breath_swell_hz.max(0.0);
        self.swell_phase = wrap_phase(self.swell_phase + dt * swell_hz * TAU);
        self.phrase_phase = wrap_phase(self.phrase_phase + dt * 0.22 * TAU);

        let swell_depth = self.profile.breath_swell_depth.clamp(0.0, 0.08);
        let reserve_bias = (self.air_reserve - 0.5) * 0.02;
        let breath_pressure_mod = if active_note {
            (1.0 + swell_depth * self.swell_phase.sin() + reserve_bias).clamp(0.90, 1.10)
        } else {
            1.0
        };

        let rubato_depth = self.profile.phrase_rubato_depth.clamp(0.0, 0.15);
        let rubato_offset = (rubato_depth * self.phrase_phase.sin()).clamp(-rubato_depth, rubato_depth);

        // 5. Rest catch-breath cue.
        let suggest_catch_breath =
            !active_note && self.air_reserve < self.profile.breath_alert_threshold.clamp(0.0, 1.0);

        VirtuosoFrame {
            air_reserve: self.air_reserve,
            embouchure_effort: self.embouchure_effort,
            fatigue_warmth: self.fatigue_warmth,
            breath_pressure_mod,
            rubato_offset,
            suggest_catch_breath,
        }
    }

    /// Smooth wild sustain knob jitter while keeping note attacks crisp.
    pub fn apply_expression_slew(&mut self, target: f64, dt_s: f64, is_attack: bool) -> f64 {
        let clamped_target = clamp_unit(target, self.expr_state);
        if !self.has_expr_state {
            self.expr_state = clamped_target;
            self.has_expr_state = true;
            return self.expr_state;
        }
        let dt = sanitize_dt(dt_s);
        if dt <= 0.0 {
            return self.expr_state;
        }
        let tau = if is_attack {
            self.profile.expression_attack_tau_s.max(1e-4)
        } else {
            self.profile.expression_sustain_tau_s.max(1e-4)
        };
        let alpha = exp_alpha(dt, tau);
        self.expr_state =
            (self.expr_state + alpha * (clamped_target - self.expr_state)).clamp(0.0, 1.0);
        self.expr_state
    }

    #[inline]
    fn push_pb_history(&mut self, val: i32) {
        self.pb_history[0] = self.pb_history[1];
        self.pb_history[1] = val;
        if self.pb_count < 2 {
            self.pb_count += 1;
        }
    }
}

/// Typed event payload for batch hygiene processing with [`clean_event_stream`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum VirtuosoEventKind {
    NoteOn { note: u8, velocity: u8 },
    NoteOff { note: u8 },
    PitchBend { value: i32 },
    Expression { value: f64 },
    Control { cc: u8, value: u8 },
}

/// Timestamped performance event for offline batch hygiene.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct VirtuosoEvent {
    pub time_s: f64,
    pub kind: VirtuosoEventKind,
}

impl VirtuosoEvent {
    pub const fn note_on(time_s: f64, note: u8, velocity: u8) -> Self {
        Self {
            time_s,
            kind: VirtuosoEventKind::NoteOn { note, velocity },
        }
    }

    pub const fn note_off(time_s: f64, note: u8) -> Self {
        Self {
            time_s,
            kind: VirtuosoEventKind::NoteOff { note },
        }
    }

    pub const fn pitch_bend(time_s: f64, value: i32) -> Self {
        Self {
            time_s,
            kind: VirtuosoEventKind::PitchBend { value },
        }
    }

    pub const fn expression(time_s: f64, value: f64) -> Self {
        Self {
            time_s,
            kind: VirtuosoEventKind::Expression { value },
        }
    }

    pub const fn control(time_s: f64, cc: u8, value: u8) -> Self {
        Self {
            time_s,
            kind: VirtuosoEventKind::Control { cc, value },
        }
    }
}

/// Summary receipt returned by [`clean_event_stream`].
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct HygieneStats {
    pub stutters_pruned: usize,
    pub stutter_events_removed: usize,
    pub pb_spikes_despiked: usize,
    pub pb_slew_clamps: usize,
    pub pb_max_intranote_jump_before: i32,
    pub pb_max_intranote_jump_after: i32,
    pub expression_events_smoothed: usize,
    pub cc11_events_preserved: usize,
}

/// Measure maximum consecutive intra-note pitch-bend jump outside the
/// note-boundary grace window `[t_on, t_on + boundary_grace_s]`.
pub fn measure_max_intranote_pb_jump(events: &[VirtuosoEvent], boundary_grace_s: f64) -> i32 {
    let grace = boundary_grace_s.max(0.0);
    let mut max_jump = 0i32;

    for (t_on, pb_indices) in partition_pb_note_segments(events) {
        if pb_indices.len() < 2 {
            continue;
        }
        for pair in pb_indices.windows(2) {
            let prev = &events[pair[0]];
            let curr = &events[pair[1]];
            if let Some(note_t) = t_on {
                if (curr.time_s - note_t) <= grace {
                    continue;
                }
            }
            if let (
                VirtuosoEventKind::PitchBend { value: v_prev },
                VirtuosoEventKind::PitchBend { value: v_curr },
            ) = (prev.kind, curr.kind)
            {
                let jump = (clamp_pb(v_curr) - clamp_pb(v_prev)).abs();
                if jump > max_jump {
                    max_jump = jump;
                }
            }
        }
    }

    max_jump
}

/// Clean an offline `.events` / MIDI event stream using the verified 3-pass
/// pipeline:
/// 1. Micro-stutter & A-B-A bounce pruning (`< profile.min_note_dur_s`).
/// 2. Intra-note median-3 PB despiking + physical slew limiting (preserving
///    deliberate note-boundary glides).
/// 3. Attack-aware expression smoothing (leaving `cc 11` untouched).
pub fn clean_event_stream(
    events: &[VirtuosoEvent],
    profile: &VirtuosoProfile,
) -> (Vec<VirtuosoEvent>, HygieneStats) {
    let mut working: Vec<VirtuosoEvent> = events
        .iter()
        .copied()
        .map(|mut ev| {
            ev.time_s = if ev.time_s.is_finite() {
                ev.time_s.max(0.0)
            } else {
                0.0
            };
            ev
        })
        .collect();
    working.sort_by(|a, b| a.time_s.total_cmp(&b.time_s));

    let mut stats = HygieneStats {
        pb_max_intranote_jump_before: measure_max_intranote_pb_jump(
            &working,
            profile.boundary_grace_s,
        ),
        ..HygieneStats::default()
    };

    // Pass 1: Micro-stutter & A-B-A bounce pruning.
    let (mut cur, pruned, removed) = prune_micro_stutters_batch(&working, profile.min_note_dur_s);
    stats.stutters_pruned = pruned;
    stats.stutter_events_removed = removed;

    // Pass 2: Intra-note median-3 PB despiker & physical slew limiter.
    let (despiked, slew_clamps) = clean_pitch_bend_batch(&mut cur, profile);
    stats.pb_spikes_despiked = despiked;
    stats.pb_slew_clamps = slew_clamps;

    // Pass 3: Attack-aware expression slew smoothing (preserves `cc 11`).
    let mut engine = VirtuosoEngine::new(*profile);
    let mut last_on_t: Option<f64> = None;
    let mut last_expr_t: Option<f64> = None;
    let grace = profile.boundary_grace_s.max(0.0);

    for ev in &mut cur {
        match ev.kind {
            VirtuosoEventKind::NoteOn { .. } => {
                last_on_t = Some(ev.time_s);
            }
            VirtuosoEventKind::Control { cc: 11, .. } => {
                stats.cc11_events_preserved += 1;
            }
            VirtuosoEventKind::Expression { value } => {
                let dt = last_expr_t.map_or(0.0, |prev_t| (ev.time_s - prev_t).max(0.0));
                let is_attack = last_on_t.is_some_and(|on_t| (ev.time_s - on_t).abs() <= grace);
                let smoothed = engine.apply_expression_slew(value, dt, is_attack);
                ev.kind = VirtuosoEventKind::Expression { value: smoothed };
                last_expr_t = Some(ev.time_s);
                stats.expression_events_smoothed += 1;
            }
            _ => {}
        }
    }

    stats.pb_max_intranote_jump_after =
        measure_max_intranote_pb_jump(&cur, profile.boundary_grace_s);

    (cur, stats)
}

fn prune_micro_stutters_batch(
    events: &[VirtuosoEvent],
    min_note_dur_s: f64,
) -> (Vec<VirtuosoEvent>, usize, usize) {
    let min_dur = min_note_dur_s.max(0.0);
    let mut cur = events.to_vec();
    let mut stutters_pruned = 0usize;
    let mut events_removed = 0usize;

    loop {
        let on_indices: Vec<usize> = cur
            .iter()
            .enumerate()
            .filter_map(|(i, e)| match e.kind {
                VirtuosoEventKind::NoteOn { .. } => Some(i),
                _ => None,
            })
            .collect();

        let mut remove_flags = vec![false; cur.len()];
        let mut found = false;

        // Sub-pass A: A-B-A micro-bounce (`t2 - t1 < min_dur`).
        if on_indices.len() >= 3 {
            for win in on_indices.windows(3) {
                let (i0, i1, i2) = (win[0], win[1], win[2]);
                let (p0, p1, p2) = match (cur[i0].kind, cur[i1].kind, cur[i2].kind) {
                    (
                        VirtuosoEventKind::NoteOn { note: n0, .. },
                        VirtuosoEventKind::NoteOn { note: n1, .. },
                        VirtuosoEventKind::NoteOn { note: n2, .. },
                    ) => (n0, n1, n2),
                    _ => continue,
                };
                if p0 == p2 && p1 != p0 && (cur[i2].time_s - cur[i1].time_s) < min_dur {
                    remove_flags[i1] = true;
                    remove_flags[i2] = true;
                    // Remove intermediate `off A` triggered for the spurious `on B`.
                    for (j, ev) in cur.iter().enumerate().take(i2).skip(i1 + 1) {
                        if matches!(ev.kind, VirtuosoEventKind::NoteOff { note } if note == p0) {
                            remove_flags[j] = true;
                            break;
                        }
                    }
                    // Remove the first `off B` after `on B` (before any subsequent `on B`).
                    for (j, ev) in cur.iter().enumerate().skip(i1 + 1) {
                        match ev.kind {
                            VirtuosoEventKind::NoteOn { note, .. } if note == p1 => break,
                            VirtuosoEventKind::NoteOff { note } if note == p1 => {
                                remove_flags[j] = true;
                                break;
                            }
                            _ => {}
                        }
                    }
                    stutters_pruned += 1;
                    found = true;
                    break;
                }
            }
        }

        // Sub-pass B: Same-pitch micro-retrigger or short off->on gap.
        if !found && on_indices.len() >= 2 {
            for win in on_indices.windows(2) {
                let (i0, i1) = (win[0], win[1]);
                let (p0, p1) = match (cur[i0].kind, cur[i1].kind) {
                    (
                        VirtuosoEventKind::NoteOn { note: n0, .. },
                        VirtuosoEventKind::NoteOn { note: n1, .. },
                    ) => (n0, n1),
                    _ => continue,
                };
                if p0 != p1 {
                    continue;
                }
                let inter_offs: Vec<usize> = cur
                    .iter()
                    .enumerate()
                    .take(i1)
                    .skip(i0 + 1)
                    .filter_map(|(j, ev)| match ev.kind {
                        VirtuosoEventKind::NoteOff { note } if note == p0 => Some(j),
                        _ => None,
                    })
                    .collect();
                let short_retrigger = (cur[i1].time_s - cur[i0].time_s) < min_dur;
                let short_gap = inter_offs
                    .last()
                    .is_some_and(|&off_i| (cur[i1].time_s - cur[off_i].time_s) < min_dur);
                if short_retrigger || short_gap {
                    remove_flags[i1] = true;
                    for j in inter_offs {
                        remove_flags[j] = true;
                    }
                    stutters_pruned += 1;
                    found = true;
                    break;
                }
            }
        }

        if !found {
            break;
        }

        let removed_here = remove_flags.iter().filter(|&&f| f).count();
        events_removed += removed_here;
        let mut next = Vec::with_capacity(cur.len().saturating_sub(removed_here));
        for (ev, remove) in cur.into_iter().zip(remove_flags) {
            if !remove {
                next.push(ev);
            }
        }
        cur = next;
    }

    (cur, stutters_pruned, events_removed)
}

fn partition_pb_note_segments(events: &[VirtuosoEvent]) -> Vec<(Option<f64>, Vec<usize>)> {
    let on_positions: Vec<usize> = events
        .iter()
        .enumerate()
        .filter_map(|(i, e)| match e.kind {
            VirtuosoEventKind::NoteOn { .. } => Some(i),
            _ => None,
        })
        .collect();

    if on_positions.is_empty() {
        let pb_indices: Vec<usize> = events
            .iter()
            .enumerate()
            .filter_map(|(i, e)| match e.kind {
                VirtuosoEventKind::PitchBend { .. } => Some(i),
                _ => None,
            })
            .collect();
        return if pb_indices.is_empty() {
            Vec::new()
        } else {
            vec![(None, pb_indices)]
        };
    }

    // Include any `pb` placed at the exact same timestamp immediately preceding `NoteOn`.
    let mut seg_starts: Vec<(usize, f64)> = Vec::with_capacity(on_positions.len());
    for on_idx in on_positions {
        let t_on = events[on_idx].time_s;
        let mut start_idx = on_idx;
        while start_idx > 0
            && matches!(events[start_idx - 1].kind, VirtuosoEventKind::PitchBend { .. })
            && (events[start_idx - 1].time_s - t_on).abs() <= 1e-6
        {
            start_idx -= 1;
        }
        seg_starts.push((start_idx, t_on));
    }

    let mut segments = Vec::with_capacity(seg_starts.len() + 1);
    let first_start = seg_starts[0].0;
    let pre_pbs: Vec<usize> = events
        .iter()
        .enumerate()
        .take(first_start)
        .filter_map(|(i, e)| match e.kind {
            VirtuosoEventKind::PitchBend { .. } => Some(i),
            _ => None,
        })
        .collect();
    if !pre_pbs.is_empty() {
        segments.push((None, pre_pbs));
    }

    for (s_idx, &(start_i, t_on)) in seg_starts.iter().enumerate() {
        let end_i = if s_idx + 1 < seg_starts.len() {
            seg_starts[s_idx + 1].0
        } else {
            events.len()
        };
        let pbs: Vec<usize> = events
            .iter()
            .enumerate()
            .take(end_i)
            .skip(start_i)
            .filter_map(|(i, e)| match e.kind {
                VirtuosoEventKind::PitchBend { .. } => Some(i),
                _ => None,
            })
            .collect();
        if !pbs.is_empty() {
            segments.push((Some(t_on), pbs));
        }
    }

    segments
}

fn clean_pitch_bend_batch(events: &mut [VirtuosoEvent], profile: &VirtuosoProfile) -> (usize, usize) {
    let grace = profile.boundary_grace_s.max(0.0);
    let spike_thresh = profile.pb_spike_threshold.max(0.0);
    let max_slew_per_10ms = profile.max_pb_slew_per_10ms.max(0.0);
    let segments = partition_pb_note_segments(events);

    let mut spikes_despiked = 0usize;
    let mut slew_clamps = 0usize;

    for (t_on, pb_indices) in segments {
        if pb_indices.len() < 2 {
            continue;
        }
        let times: Vec<f64> = pb_indices.iter().map(|&i| events[i].time_s).collect();
        let vals: Vec<i32> = pb_indices
            .iter()
            .map(|&i| match events[i].kind {
                VirtuosoEventKind::PitchBend { value } => clamp_pb(value),
                _ => PB_CENTER,
            })
            .collect();

        let in_grace = |t: f64| t_on.is_some_and(|note_t| (t - note_t) <= grace);

        // Step 1: Non-causal median-3 single-frame outlier despiker.
        let mut despiked = vals.clone();
        for k in 1..(vals.len() - 1) {
            if in_grace(times[k]) {
                continue;
            }
            let med = median3(vals[k - 1], vals[k], vals[k + 1]);
            if ((vals[k] - med).abs() as f64) > spike_thresh {
                despiked[k] = med;
                spikes_despiked += 1;
            }
        }

        // Step 2: Physical intra-note slew limiter.
        let mut slewed = despiked;
        for k in 1..slewed.len() {
            if in_grace(times[k]) {
                continue;
            }
            let dt_ms = (times[k] - times[k - 1]) * 1000.0;
            let max_step = pb_max_step(max_slew_per_10ms, dt_ms);
            let prev_v = slewed[k - 1];
            let curr_v = slewed[k];
            let delta = curr_v - prev_v;
            if (delta.abs() as f64) > max_step {
                let step = max_step.floor() as i32;
                let signed_step = if delta > 0 { step } else { -step };
                slewed[k] = clamp_pb(prev_v.saturating_add(signed_step));
                slew_clamps += 1;
            }
        }

        for (&idx, new_val) in pb_indices.iter().zip(slewed.into_iter()) {
            events[idx].kind = VirtuosoEventKind::PitchBend {
                value: clamp_pb(new_val),
            };
        }
    }

    (spikes_despiked, slew_clamps)
}

#[inline]
fn clamp_pb(pb: i32) -> i32 {
    pb.clamp(PB_MIN, PB_MAX)
}

#[inline]
fn median3(a: i32, b: i32, c: i32) -> i32 {
    let min_ab = a.min(b);
    let max_ab = a.max(b);
    if c < min_ab {
        min_ab
    } else if c > max_ab {
        max_ab
    } else {
        c
    }
}

#[inline]
fn pb_max_step(max_slew_per_10ms: f64, dt_ms: f64) -> f64 {
    let slew = if max_slew_per_10ms.is_finite() {
        max_slew_per_10ms.max(0.0)
    } else {
        0.0
    };
    if !dt_ms.is_finite() || dt_ms <= 0.0 {
        return slew;
    }
    let eff_dt_ms = dt_ms.clamp(1.0, 50.0);
    slew * (eff_dt_ms / 10.0)
}

#[inline]
fn sanitize_time(t_s: f64, fallback: f64) -> f64 {
    if t_s.is_finite() && t_s >= 0.0 {
        t_s
    } else {
        fallback.max(0.0)
    }
}

#[inline]
fn sanitize_dt(dt_s: f64) -> f64 {
    if dt_s.is_finite() && dt_s > 0.0 {
        dt_s.min(60.0)
    } else {
        0.0
    }
}

#[inline]
fn clamp_unit(val: f64, fallback: f64) -> f64 {
    if val.is_finite() {
        val.clamp(0.0, 1.0)
    } else {
        fallback.clamp(0.0, 1.0)
    }
}

#[inline]
fn exp_alpha(dt_s: f64, tau_s: f64) -> f64 {
    if dt_s <= 0.0 || tau_s <= 0.0 {
        return 0.0;
    }
    (1.0 - (-dt_s / tau_s).exp()).clamp(0.0, 1.0)
}

#[inline]
fn wrap_phase(phase: f64) -> f64 {
    if !phase.is_finite() {
        return 0.0;
    }
    phase.rem_euclid(TAU)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn assert_frame_finite_and_bounded(f: VirtuosoFrame) {
        assert!(f.air_reserve.is_finite() && (0.0..=1.0).contains(&f.air_reserve));
        assert!(
            f.embouchure_effort.is_finite() && (0.0..=1.0).contains(&f.embouchure_effort)
        );
        assert!(f.fatigue_warmth.is_finite() && (0.0..=1.0).contains(&f.fatigue_warmth));
        assert!(
            f.breath_pressure_mod.is_finite() && (0.90..=1.10).contains(&f.breath_pressure_mod)
        );
        assert!(f.rubato_offset.is_finite() && f.rubato_offset.abs() <= 0.15);
    }

    #[test]
    fn all_six_profiles_have_sane_physical_defaults() {
        let profiles = [
            VirtuosoProfile::brass_solo(),
            VirtuosoProfile::flugelhorn_jazz(),
            VirtuosoProfile::reed_solo(),
            VirtuosoProfile::bowed_solo(),
            VirtuosoProfile::plucked_solo(),
            VirtuosoProfile::vocal_solo(),
        ];
        for p in profiles {
            assert!(!p.name.is_empty());
            assert!(p.max_pb_slew_per_10ms > 0.0 && p.max_pb_slew_per_10ms.is_finite());
            assert!(p.pb_spike_threshold > 0.0 && p.pb_spike_threshold.is_finite());
            assert!((p.min_note_dur_s - 0.045).abs() < 1e-9);
            assert!(p.lung_capacity_s > 0.0);
            assert!(p.breath_recovery_rate > 0.0);
            assert!(p.embouchure_tau_s > 0.0);
            assert!(p.phrase_rubato_depth >= 0.0);
        }
    }

    #[test]
    fn batch_despikes_exact_12s_sawtooth_pb_spike() {
        let profile = VirtuosoProfile::flugelhorn_jazz();
        let raw = [
            VirtuosoEvent::pitch_bend(12.3680, 5704),
            VirtuosoEvent::note_on(12.3680, 72, 110),
            VirtuosoEvent::pitch_bend(12.3840, 6149),
            VirtuosoEvent::pitch_bend(12.3940, 6752),
            VirtuosoEvent::pitch_bend(12.4040, 7242),
            VirtuosoEvent::pitch_bend(12.4140, 7912),
            VirtuosoEvent::pitch_bend(12.4240, 8287),
            VirtuosoEvent::pitch_bend(12.4340, 8049),
            VirtuosoEvent::pitch_bend(12.4440, 5922),
            VirtuosoEvent::pitch_bend(12.4540, 5534),
            VirtuosoEvent::pitch_bend(12.4640, 7031),
            VirtuosoEvent::pitch_bend(12.4740, 5624),
            VirtuosoEvent::pitch_bend(12.4840, 5611),
            VirtuosoEvent::pitch_bend(12.5580, 4915),
            VirtuosoEvent::note_on(12.5580, 70, 116),
            VirtuosoEvent::pitch_bend(12.5740, 8149),
            VirtuosoEvent::note_off(12.5780, 72),
            VirtuosoEvent::pitch_bend(12.5840, 8827),
            VirtuosoEvent::note_off(12.8000, 70),
        ];

        assert!(measure_max_intranote_pb_jump(&raw, profile.boundary_grace_s) >= 1497);

        let (cleaned, stats) = clean_event_stream(&raw, &profile);
        assert!(stats.pb_spikes_despiked >= 1);
        assert!(stats.pb_max_intranote_jump_after <= 380);
        assert!(
            measure_max_intranote_pb_jump(&cleaned, profile.boundary_grace_s) <= 380,
            "max jump after clean exceeded 380"
        );

        // Verify deliberate note-boundary legato glide (12.5580 -> 12.5740) is preserved.
        let pb_at = |t: f64| -> Option<i32> {
            cleaned.iter().find_map(|e| match e.kind {
                VirtuosoEventKind::PitchBend { value } if (e.time_s - t).abs() < 1e-4 => Some(value),
                _ => None,
            })
        };
        assert_eq!(pb_at(12.5580), Some(4915));
        assert_eq!(pb_at(12.5740), Some(8149));
    }

    #[test]
    fn batch_pure_isolated_5534_7031_5624_median3() {
        let profile = VirtuosoProfile::brass_solo();
        let raw = [
            VirtuosoEvent::note_on(0.000, 72, 100),
            VirtuosoEvent::pitch_bend(0.100, 5534),
            VirtuosoEvent::pitch_bend(0.110, 7031),
            VirtuosoEvent::pitch_bend(0.120, 5624),
            VirtuosoEvent::pitch_bend(0.130, 5611),
            VirtuosoEvent::note_off(0.200, 72),
        ];
        assert_eq!(measure_max_intranote_pb_jump(&raw, profile.boundary_grace_s), 1497);

        let (cleaned, stats) = clean_event_stream(&raw, &profile);
        assert_eq!(stats.pb_spikes_despiked, 1);
        assert!(stats.pb_max_intranote_jump_after <= 380);
        let pbs: Vec<i32> = cleaned
            .iter()
            .filter_map(|e| match e.kind {
                VirtuosoEventKind::PitchBend { value } => Some(value),
                _ => None,
            })
            .collect();
        assert_eq!(pbs, vec![5534, 5624, 5624, 5611]);
    }

    #[test]
    fn streaming_pb_limits_5534_7031_5624_sawtooth_and_preserves_boundary_glide() {
        let mut engine = VirtuosoEngine::new(VirtuosoProfile::flugelhorn_jazz());
        // Outside note: boundary glide passes straight through.
        assert_eq!(engine.process_pitch_bend(0.000, 4915, false), 4915);
        // Entering new note: deliberate reset preserved.
        assert_eq!(engine.process_pitch_bend(0.050, 8149, true), 8149);
        // Inside note grace window (<= 25 ms): glide preserved.
        assert_eq!(engine.process_pitch_bend(0.066, 8827, true), 8827);

        // Steady intra-note baseline -> sawtooth spike strictly slew-limited to <= 380.
        let p0 = engine.process_pitch_bend(0.100, 5534, true);
        let p1 = engine.process_pitch_bend(0.110, 7031, true);
        let p2 = engine.process_pitch_bend(0.120, 5624, true);
        assert!(
            (p1 - p0).abs() <= 380,
            "streaming spike jump {} exceeded 380 (p0={p0}, p1={p1})",
            (p1 - p0).abs()
        );
        assert!(
            (p2 - p1).abs() <= 380,
            "streaming recovery jump {} exceeded 380 (p1={p1}, p2={p2})",
            (p2 - p1).abs()
        );
    }

    #[test]
    fn prunes_exact_8358_8398_40ms_aba_bounce_and_keeps_valid_notes() {
        let profile = VirtuosoProfile::flugelhorn_jazz();
        let raw = [
            VirtuosoEvent::note_on(8.1680, 76, 118),
            VirtuosoEvent::note_off(8.1880, 77),
            VirtuosoEvent::note_on(8.3580, 77, 111),
            VirtuosoEvent::note_off(8.3780, 76),
            VirtuosoEvent::note_on(8.3980, 76, 117), // 40 ms A-B-A bounce -> prune
            VirtuosoEvent::note_off(8.4180, 77),
            VirtuosoEvent::note_on(8.4780, 77, 116), // 120 ms valid note -> keep
            VirtuosoEvent::note_off(8.4980, 76),
        ];

        let (cleaned, stats) = clean_event_stream(&raw, &profile);
        assert_eq!(stats.stutters_pruned, 1);
        assert_eq!(stats.stutter_events_removed, 4);

        let ons: Vec<(i32, u8)> = cleaned
            .iter()
            .filter_map(|e| match e.kind {
                VirtuosoEventKind::NoteOn { note, .. } => {
                    Some(((e.time_s * 1000.0).round() as i32, note))
                }
                _ => None,
            })
            .collect();
        assert_eq!(ons, vec![(8168, 76), (8478, 77)]);
    }

    #[test]
    fn streaming_accept_note_on_rejects_micro_stutter_and_keeps_fast_passages() {
        let mut engine = VirtuosoEngine::new(VirtuosoProfile::brass_solo());
        assert!(engine.accept_note_on(8.1680, 76, 118));
        assert!(engine.accept_note_on(8.3580, 77, 111));
        engine.register_note_off(8.3780, 76);
        // 40 ms A-B-A bounce back to 76 -> rejected.
        assert!(!engine.accept_note_on(8.3980, 76, 117));
        // Distinct pitch fast run (C5 -> D5 -> E5 at 30 ms intervals) -> accepted.
        assert!(engine.accept_note_on(9.000, 72, 100));
        assert!(engine.accept_note_on(9.030, 74, 102));
        assert!(engine.accept_note_on(9.060, 76, 104));
        // Valid >= 45 ms same-pitch retrigger -> accepted.
        assert!(engine.accept_note_on(9.110, 76, 108));
        // Zero velocity -> rejected.
        assert!(!engine.accept_note_on(9.200, 76, 0));
    }

    #[test]
    fn lung_reserve_drains_monotonically_recovers_and_suggests_catch_breath() {
        let mut engine = VirtuosoEngine::new(VirtuosoProfile::brass_solo());
        let mut prev_air = engine.air_reserve();
        assert!((prev_air - 1.0).abs() < 1e-12);

        // Sustain play for 8.0 s -> monotonic drain and no catch-breath prompt mid-note.
        for _ in 0..80 {
            let frame = engine.tick_biomechanics(0.1, true, 0.85);
            assert_frame_finite_and_bounded(frame);
            assert!(
                frame.air_reserve <= prev_air,
                "air increased during sustained play: {} > {}",
                frame.air_reserve,
                prev_air
            );
            assert!(!frame.suggest_catch_breath);
            prev_air = frame.air_reserve;
        }
        assert!(prev_air < engine.profile().breath_alert_threshold);

        // First rest frame with low reserve -> must suggest catch breath.
        let rest_frame = engine.tick_biomechanics(0.01, false, 0.0);
        assert_frame_finite_and_bounded(rest_frame);
        assert!(rest_frame.suggest_catch_breath);
        assert!(rest_frame.air_reserve > prev_air);

        // Recover back above threshold over 1.0 s rest.
        let mut recovered = rest_frame.air_reserve;
        for _ in 0..20 {
            let frame = engine.tick_biomechanics(0.05, false, 0.0);
            assert_frame_finite_and_bounded(frame);
            assert!(frame.air_reserve >= recovered);
            recovered = frame.air_reserve;
        }
        assert!((recovered - 1.0).abs() < 1e-9);
    }

    #[test]
    fn expression_slew_keeps_attacks_crisp_and_smooths_sustain_jitter() {
        let mut engine = VirtuosoEngine::new(VirtuosoProfile::flugelhorn_jazz());
        // Initialize at 0.2.
        let start = engine.apply_expression_slew(0.2, 0.01, true);
        assert!((start - 0.2).abs() < 1e-9);

        // Attack step toward 0.95 over 16 ms should move dramatically (> 65% of gap).
        let atk = engine.apply_expression_slew(0.95, 0.016, true);
        assert!(atk > 0.70, "attack was sluggish: {atk}");

        // Sustain rail-to-rail 16 ms jitter should stay tightly damped at steady state.
        let mut min_v = 1.0f64;
        let mut max_v = 0.0f64;
        for i in 0..80 {
            let target = if i % 2 == 0 { 0.0 } else { 1.0 };
            let v = engine.apply_expression_slew(target, 0.016, false);
            assert!(v.is_finite() && (0.0..=1.0).contains(&v));
            if i >= 50 {
                min_v = min_v.min(v);
                max_v = max_v.max(v);
            }
        }
        assert!(
            max_v - min_v < 0.08,
            "sustain jitter not damped: span={}",
            max_v - min_v
        );
    }

    #[test]
    fn edge_cases_produce_zero_nan_or_inf_and_stay_bounded() {
        let mut engine = VirtuosoEngine::new(VirtuosoProfile::vocal_solo());

        // Extreme / non-finite biomechanics inputs.
        for (dt, active, dyn_v) in [
            (0.0, true, 0.5),
            (-1.5, true, 0.8),
            (f64::NAN, true, f64::NAN),
            (f64::INFINITY, false, f64::NEG_INFINITY),
            (1000.0, true, 99.0),
            (1000.0, false, -5.0),
        ] {
            assert_frame_finite_and_bounded(engine.tick_biomechanics(dt, active, dyn_v));
        }

        // Extreme / non-finite expression inputs.
        for (target, dt, atk) in [
            (f64::NAN, 0.01, false),
            (f64::INFINITY, -0.5, true),
            (-999.0, 0.0, false),
            (999.0, f64::NAN, true),
        ] {
            let v = engine.apply_expression_slew(target, dt, atk);
            assert!(v.is_finite() && (0.0..=1.0).contains(&v));
        }

        // Extreme pitch-bend & timestamps.
        let p_lo = engine.process_pitch_bend(f64::NAN, i32::MIN, true);
        let p_hi = engine.process_pitch_bend(f64::INFINITY, i32::MAX, false);
        assert!((PB_MIN..=PB_MAX).contains(&p_lo));
        assert!((PB_MIN..=PB_MAX).contains(&p_hi));

        // Invalid note-on inputs never panic.
        assert!(!engine.accept_note_on(f64::NAN, 60, 100));
        assert!(!engine.accept_note_on(-1.0, 60, 100));
        assert!(engine.accept_note_on(1.0, 255, 127));
    }

    #[test]
    fn batch_preserves_cc11_events_bit_for_bit() {
        let profile = VirtuosoProfile::brass_solo();
        let raw = [
            VirtuosoEvent::control(0.000, 11, 12),
            VirtuosoEvent::expression(0.000, 0.0),
            VirtuosoEvent::note_on(0.010, 60, 100),
            VirtuosoEvent::control(0.010, 11, 127),
            VirtuosoEvent::expression(0.026, 1.0),
            VirtuosoEvent::expression(0.042, 0.0),
            VirtuosoEvent::control(0.042, 11, 80),
            VirtuosoEvent::note_off(0.300, 60),
        ];

        let (cleaned, stats) = clean_event_stream(&raw, &profile);
        assert_eq!(stats.cc11_events_preserved, 3);
        let cc11_raw: Vec<u8> = raw
            .iter()
            .filter_map(|e| match e.kind {
                VirtuosoEventKind::Control { cc: 11, value } => Some(value),
                _ => None,
            })
            .collect();
        let cc11_clean: Vec<u8> = cleaned
            .iter()
            .filter_map(|e| match e.kind {
                VirtuosoEventKind::Control { cc: 11, value } => Some(value),
                _ => None,
            })
            .collect();
        assert_eq!(cc11_clean, cc11_raw);
    }
}
