#![deny(warnings)]

//! Clean-room Ensemble Orchestration Engine (`ensemble_engine`).
//!
//! Zero-dependency Rust middleware that turns a single MIDI performance stream
//! into a realistic multi-player acoustic ensemble (up to 16 virtual players),
//! implementing:
//! - [`coalescer`]: Live Input Analysis Window (chord coalescing & legato detection)
//! - [`voice_leading`]: Optimal Voice-Leading, Range/Overlap rules, Memory Affinity & Polyphony Lock
//! - [`dynamics`]: Keyboard Dynamic Translation Modes (`Classic`, `Hybrid`, `Velocity`)
//! - [`humanizer`]: Three-Axis Ensemble Humanization (`Time`, `Pitch`, `Dynamics/Timbre`)
//! - [`macros`]: Many-to-Many Macro Matrix, 8 Conductor Actions, 12-Degree Microtuning & 2D Stage

pub mod coalescer;
pub mod dynamics;
pub mod humanizer;
pub mod macros;
pub mod voice_leading;

use coalescer::InputCoalescer;
use dynamics::{DynamicTranslator, VelocityMode};
use humanizer::EnsembleHumanizer;
use macros::{
    MacroMatrix, MacroTarget, MicroTuningConfig, StageConfig, StageLayout, CC_EXPRESSION,
    CC_SOSTENUTO, CC_SUSTAIN,
};
use voice_leading::{InstrumentGroupConfig, PlayerAssignment, TransposeMode, VoiceLeadingSolver};

pub use crate::player_state::{CrossVoiceCoupler, EnsembleContext, EnsembleContextBuilder};

/// Trait implemented by any monophonic physical-modeling synth voice
/// (`StringsSynth`, `BrassSynth`, `ReedSynth`, `FluteSynth`, `BassSynth`,
/// `PianoSynth`, `PluckedSynth`) to plug directly into [`EnsembleEngine`].
pub trait EnsembleVoice {
    /// Start a new articulated note at `freq_hz` with normalized `velocity` (`0..1`),
    /// `expression` (`0..1`), and `attack_ms`.
    fn note_on(&mut self, freq_hz: f32, velocity: f32, expression: f32, attack_ms: f32);

    /// Smoothly transition pitch without re-triggering the bow/breath attack.
    fn legato_to(&mut self, freq_hz: f32, expression: f32);

    /// Release the currently sounding note.
    fn note_off(&mut self);

    /// Update continuous expression / bow pressure / breath pressure (`0..1`).
    fn set_expression(&mut self, expression: f32);

    /// Update continuous pitch (Hz) for humanization wander / vibrato / microtuning.
    fn set_pitch_hz(&mut self, freq_hz: f32);

    /// Apply a routed macro parameter value (`0..1`). Default no-op.
    fn set_macro_target(&mut self, _target: MacroTarget, _value: f32) {}

    /// Toggle one of the 8 Conductor Actions (`0..8`). Default no-op.
    fn set_action(&mut self, _action_index: usize, _active: bool) {}

    /// Render the next mono audio sample at `sample_rate`.
    fn next_sample(&mut self, sample_rate: f32) -> f32;
}

/// Scheduled delayed trigger awaiting Human Touch + Stage propagation delay.
#[derive(Debug, Clone, Copy)]
struct DelayedTrigger {
    fire_time_sec: f64,
    player_id: usize,
    pitch: u8,
    freq_hz: f32,
    velocity: f32,
    expression: f32,
    attack_ms: f32,
    is_legato: bool,
    gain_scale: f32,
    static_detune_cents: f32,
}

/// Complete preset descriptor for constructing an [`EnsembleEngine`].
#[derive(Debug, Clone)]
pub struct EnsemblePreset {
    pub name: &'static str,
    pub groups: Vec<InstrumentGroupConfig>,
    pub analysis_ms: f64,
    pub max_human_time_ms: f32,
    pub velocity_mode: VelocityMode,
    pub stage_layout: StageLayout,
}

impl EnsemblePreset {
    /// Total number of virtual players in this preset.
    pub fn num_players(&self) -> usize {
        self.groups.iter().map(|g| g.player_indices.len()).sum()
    }

    /// **Chamber Strings Med** (8 players): 4 Violins, 2 Violas, 2 Cellos,
    /// 3-semitone cross-section overlaps, 20 ms analysis window.
    pub fn chamber_strings_med() -> Self {
        Self {
            name: "ChamberStringsMed",
            groups: vec![
                InstrumentGroupConfig {
                    name: "Cellos".into(),
                    player_indices: vec![0, 1],
                    low_key: 36,  // C2
                    high_key: 69, // A4
                    low_overlap: 0,
                    high_overlap: 3,
                    max_polyphony: 2,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Violas".into(),
                    player_indices: vec![2, 3],
                    low_key: 48,  // C3
                    high_key: 76, // E5
                    low_overlap: 3,
                    high_overlap: 3,
                    max_polyphony: 2,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Violins".into(),
                    player_indices: vec![4, 5, 6, 7],
                    low_key: 55,   // G3
                    high_key: 100, // E7
                    low_overlap: 3,
                    high_overlap: 0,
                    max_polyphony: 4,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
            ],
            analysis_ms: 20.0,
            max_human_time_ms: 16.0,
            velocity_mode: VelocityMode::Hybrid,
            stage_layout: StageLayout::OrchestralPosition,
        }
    }

    /// **Orchestral Brass Full** (16 players): 2 Tubas, 3 Bass Trombones,
    /// 4 Tenor Trombones, 5 Trumpets, 2 Piccolo Trumpets, 15 ms analysis window.
    pub fn orchestral_brass_full() -> Self {
        Self {
            name: "OrchestralBrassFull",
            groups: vec![
                InstrumentGroupConfig {
                    name: "Tubas".into(),
                    player_indices: vec![0, 1],
                    low_key: 28,  // E1
                    high_key: 55, // G3
                    low_overlap: 0,
                    high_overlap: 3,
                    max_polyphony: 2,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Bass Trombones".into(),
                    player_indices: vec![2, 3, 4],
                    low_key: 34,  // Bb1
                    high_key: 62, // D4
                    low_overlap: 3,
                    high_overlap: 3,
                    max_polyphony: 3,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Tenor Trombones".into(),
                    player_indices: vec![5, 6, 7, 8],
                    low_key: 40,  // E2
                    high_key: 72, // C5
                    low_overlap: 3,
                    high_overlap: 3,
                    max_polyphony: 4,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Trumpets".into(),
                    player_indices: vec![9, 10, 11, 12, 13],
                    low_key: 54,  // F#3
                    high_key: 86, // D6
                    low_overlap: 3,
                    high_overlap: 3,
                    max_polyphony: 5,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Piccolo Trumpets".into(),
                    player_indices: vec![14, 15],
                    low_key: 66,  // F#4
                    high_key: 96, // C7
                    low_overlap: 3,
                    high_overlap: 0,
                    max_polyphony: 2,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
            ],
            analysis_ms: 15.0,
            max_human_time_ms: 10.0,
            velocity_mode: VelocityMode::Hybrid,
            stage_layout: StageLayout::Rows,
        }
    }

    /// **Cinematic Flute Pad** (14 players): 3 Contrabassoons, 3 Bass Flutes,
    /// 3 Alto Flutes, 5 Concert Flutes, 20 ms analysis window.
    pub fn cinematic_flute_pad() -> Self {
        Self {
            name: "CinematicFlutePad",
            groups: vec![
                InstrumentGroupConfig {
                    name: "Contrabassoons".into(),
                    player_indices: vec![0, 1, 2],
                    low_key: 22,  // Bb0
                    high_key: 53, // F3
                    low_overlap: 0,
                    high_overlap: 3,
                    max_polyphony: 3,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Bass Flutes".into(),
                    player_indices: vec![3, 4, 5],
                    low_key: 48,  // C3
                    high_key: 79, // G5
                    low_overlap: 3,
                    high_overlap: 3,
                    max_polyphony: 3,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Alto Flutes".into(),
                    player_indices: vec![6, 7, 8],
                    low_key: 55,  // G3
                    high_key: 86, // D6
                    low_overlap: 3,
                    high_overlap: 3,
                    max_polyphony: 3,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Flutes".into(),
                    player_indices: vec![9, 10, 11, 12, 13],
                    low_key: 60,  // C4
                    high_key: 96, // C7
                    low_overlap: 3,
                    high_overlap: 0,
                    max_polyphony: 5,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
            ],
            analysis_ms: 20.0,
            max_human_time_ms: 16.0,
            velocity_mode: VelocityMode::Hybrid,
            stage_layout: StageLayout::FullStereo,
        }
    }

    /// **Pastoral Lead** (2 players): 1 Oboe + 1 Flute, tight 12 ms window.
    pub fn pastoral_lead() -> Self {
        Self {
            name: "PastoralLead",
            groups: vec![
                InstrumentGroupConfig {
                    name: "Oboe".into(),
                    player_indices: vec![0],
                    low_key: 58,  // Bb3
                    high_key: 88, // E6
                    low_overlap: 0,
                    high_overlap: 2,
                    max_polyphony: 1,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Flute".into(),
                    player_indices: vec![1],
                    low_key: 60,  // C4
                    high_key: 96, // C7
                    low_overlap: 2,
                    high_overlap: 0,
                    max_polyphony: 1,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
            ],
            analysis_ms: 12.0,
            max_human_time_ms: 10.0,
            velocity_mode: VelocityMode::Hybrid,
            stage_layout: StageLayout::DryCloseStudio,
        }
    }

    /// **Midnight Brass** (6 players): 3 Tenor Trombones + 3 Flugelhorns,
    /// warm `RowsDark` stage layout, 15 ms analysis window.
    pub fn midnight_brass() -> Self {
        Self {
            name: "MidnightBrass",
            groups: vec![
                InstrumentGroupConfig {
                    name: "Tenor Trombones".into(),
                    player_indices: vec![0, 1, 2],
                    low_key: 40,  // E2
                    high_key: 72, // C5
                    low_overlap: 0,
                    high_overlap: 3,
                    max_polyphony: 3,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
                InstrumentGroupConfig {
                    name: "Flugelhorns".into(),
                    player_indices: vec![3, 4, 5],
                    low_key: 54,  // F#3
                    high_key: 84, // C6
                    low_overlap: 3,
                    high_overlap: 0,
                    max_polyphony: 3,
                    transpose: 0,
                    transpose_mode: TransposeMode::Smart,
                },
            ],
            analysis_ms: 15.0,
            max_human_time_ms: 10.0,
            velocity_mode: VelocityMode::Hybrid,
            stage_layout: StageLayout::RowsDark,
        }
    }
}

/// Top-level clean-room Ensemble Orchestration Engine wrapping up to 16 voices.
pub struct EnsembleEngine<V: EnsembleVoice> {
    pub sample_rate: f32,
    pub coalescer: InputCoalescer,
    pub solver: VoiceLeadingSolver,
    pub dynamics: DynamicTranslator,
    pub humanizer: EnsembleHumanizer,
    pub macros: MacroMatrix,
    pub tuning: MicroTuningConfig,
    pub stage: StageConfig,
    /// Performer-level cross-source coupler (Moonshot 13; default `cross_coupling = 0.0`).
    pub coupler: CrossVoiceCoupler,
    pub voices: Vec<V>,
    /// Per-player active MIDI pitch & static humanization detune/gain.
    player_pitch: Vec<Option<u8>>,
    player_note_age_sec: Vec<f32>,
    player_detune_cents: Vec<f32>,
    player_wander_cents: Vec<f32>,
    player_gain_scale: Vec<f32>,
    player_bow_gain: Vec<f32>,
    player_tilt_lp: Vec<f32>,
    delayed_queue: Vec<DelayedTrigger>,
    last_context: EnsembleContext,
    clock_sec: f64,
    chord_hold_sec: f32,
}

impl<V: EnsembleVoice> EnsembleEngine<V> {
    /// Construct an [`EnsembleEngine`] from a preset and a matching list of voice instances.
    pub fn from_preset(preset: EnsemblePreset, voices: Vec<V>, sample_rate: f32) -> Self {
        let n = voices.len();
        let stage = StageConfig::from_layout(preset.stage_layout, n);
        let coalescer = InputCoalescer::new(preset.analysis_ms);
        let solver = VoiceLeadingSolver::new(preset.groups);
        let dynamics = DynamicTranslator::new(preset.velocity_mode);
        let humanizer = EnsembleHumanizer::new(n, preset.max_human_time_ms, 0x504F_4C59_5357_414D);
        Self {
            sample_rate: sample_rate.max(8000.0),
            coalescer,
            solver,
            dynamics,
            humanizer,
            macros: MacroMatrix::default(),
            tuning: MicroTuningConfig::default(),
            stage,
            coupler: CrossVoiceCoupler::new(0.0),
            voices,
            player_pitch: vec![None; n],
            player_note_age_sec: vec![0.0; n],
            player_detune_cents: vec![0.0; n],
            player_wander_cents: vec![0.0; n],
            player_gain_scale: vec![1.0; n],
            player_bow_gain: vec![1.0; n],
            player_tilt_lp: vec![0.0; n],
            delayed_queue: Vec::with_capacity(32),
            last_context: EnsembleContext::default(),
            clock_sec: 0.0,
            chord_hold_sec: 0.0,
        }
    }

    /// Sets performer-level cross-voice coupling strength in `[0.0, 1.0]` (`0.0` = bit-identical default).
    pub fn set_cross_coupling(&mut self, amount: f64) {
        self.coupler.set_cross_coupling(amount);
    }

    /// Returns the configured performer-level cross-voice coupling strength in `[0.0, 1.0]`.
    pub fn cross_coupling(&self) -> f64 {
        self.coupler.cross_coupling
    }

    /// Returns the most recent control-rate [`EnsembleContext`] broadcast.
    pub fn ensemble_context(&self) -> EnsembleContext {
        self.last_context
    }

    /// Ingest a MIDI Note-On event at the current engine clock time.
    pub fn note_on(&mut self, pitch: u8, velocity: u8) {
        self.coalescer.note_on(pitch, velocity, self.clock_sec);
    }

    /// Ingest a MIDI Note-Off event at the current engine clock time.
    pub fn note_off(&mut self, pitch: u8) {
        self.coalescer.note_off(pitch, self.clock_sec);
    }

    /// Ingest a MIDI Control Change (`CC11`, `CC1`, `CC19`, `CC23..28`, `CC64`, `CC66`).
    pub fn control_change(&mut self, cc_num: u8, cc_val: u8) {
        match cc_num {
            CC_EXPRESSION => {
                let expr = self.dynamics.on_cc11(cc_val as f32 / 127.0);
                for v in &mut self.voices {
                    v.set_expression(expr);
                }
            }
            CC_SUSTAIN => {
                if let Some(frame) = self.coalescer.set_sustain_pedal(cc_val >= 64, self.clock_sec) {
                    self.apply_chord_frame(frame);
                }
            }
            CC_SOSTENUTO => {
                if let Some(frame) = self
                    .coalescer
                    .set_sostenuto_pedal(cc_val >= 64, self.clock_sec)
                {
                    self.apply_chord_frame(frame);
                }
            }
            _ => {
                if self.macros.handle_cc(cc_num, cc_val).is_some() {
                    self.push_macros_to_voices();
                }
            }
        }
    }

    /// Toggle one of the 8 Conductor Actions (`0..8`) across all voices.
    pub fn set_action(&mut self, action_index: usize, active: bool) {
        self.macros.set_action(action_index, active);
        for v in &mut self.voices {
            v.set_action(action_index, active);
        }
    }

    /// Render a stereo block (`out_l.len() == out_r.len()`) at `self.sample_rate`.
    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let frames = out_l.len().min(out_r.len());
        let dt_sec = 1.0 / (self.sample_rate as f64);
        let dt_f32 = dt_sec as f32;

        // Control-rate update every 64 samples (~1.33 ms at 48 kHz)
        let mut i = 0;
        while i < frames {
            let chunk = (frames - i).min(64);
            let chunk_dt = chunk as f32 * dt_f32;

            // 1. Poll coalescer for newly completed analysis windows
            if let Some(frame) = self.coalescer.poll(self.clock_sec) {
                self.apply_chord_frame(frame);
            }

            // 2. Fire any due delayed triggers (Human Touch stagger + stage delay)
            self.dispatch_due_triggers();

            // 3. Smooth expression, continuous pitch wander, vibrato/bow decorrelation & JI chord pull
            let expr = self.dynamics.smooth_step(chunk_dt);
            let macro_vib_depth = self.macros.evaluate(0, MacroTarget::VibratoDepth);

            // Detect multi-voice harmony and bass reference without heap allocations
            let mut min_pitch: u8 = 127;
            let mut max_pitch: u8 = 0;
            let mut active_count: usize = 0;
            for pid in 0..self.voices.len() {
                if let Some(midi_p) = self.player_pitch[pid] {
                    active_count += 1;
                    if midi_p < min_pitch {
                        min_pitch = midi_p;
                    }
                    if midi_p > max_pitch {
                        max_pitch = midi_p;
                    }
                }
            }
            if active_count >= 2 && min_pitch < max_pitch {
                self.chord_hold_sec += chunk_dt;
            } else {
                self.chord_hold_sec = 0.0;
            }

            // Step per-player wander & note age, and build zero-alloc EnsembleContext
            let mut bass_cents_sum = 0.0_f32;
            let mut bass_count = 0usize;
            let mut ctx_builder = EnsembleContextBuilder::new();
            for pid in 0..self.voices.len() {
                if let Some(midi_p) = self.player_pitch[pid] {
                    self.player_note_age_sec[pid] += chunk_dt;
                    let wander_c = self.humanizer.step_pitch_wander(pid, chunk_dt);
                    self.player_wander_cents[pid] = wander_c;
                    let total_detune = self.player_detune_cents[pid] + wander_c;
                    if midi_p == min_pitch {
                        bass_cents_sum += total_detune;
                        bass_count += 1;
                    }
                    ctx_builder.push(
                        Some(midi_p),
                        total_detune as f64,
                        self.humanizer.player_vibrato_phase_rad(pid) as f64,
                        self.humanizer.is_player_reversing(pid),
                    );
                } else {
                    self.player_note_age_sec[pid] = 0.0;
                }
            }
            let bass_cents = if bass_count > 0 {
                bass_cents_sum / bass_count as f32
            } else {
                0.0
            };
            let is_multi_voice = active_count >= 2 && min_pitch < max_pitch;
            let mut live_ctx = ctx_builder.finish();
            self.last_context = live_ctx;
            let coupled = self.coupler.cross_coupling > 0.0 && live_ctx.active_count >= 2;

            for pid in 0..self.voices.len() {
                self.voices[pid].set_expression(expr);
                let (vib_c, bow_gain) = if coupled {
                    let was_rev = self.humanizer.is_player_reversing(pid);
                    let res = self.humanizer.step_vibrato_and_bow_coupled(
                        pid,
                        chunk_dt,
                        macro_vib_depth,
                        &self.coupler,
                        &live_ctx,
                    );
                    let now_rev = self.humanizer.is_player_reversing(pid);
                    if !was_rev && now_rev {
                        live_ctx.active_breaths_or_reversals =
                            live_ctx.active_breaths_or_reversals.saturating_add(1);
                    } else if was_rev && !now_rev {
                        live_ctx.active_breaths_or_reversals =
                            live_ctx.active_breaths_or_reversals.saturating_sub(1);
                    }
                    res
                } else {
                    self.humanizer
                        .step_vibrato_and_bow(pid, chunk_dt, macro_vib_depth)
                };
                self.player_bow_gain[pid] = bow_gain;
                if let Some(midi_p) = self.player_pitch[pid] {
                    let base_c = self.player_detune_cents[pid] + self.player_wander_cents[pid];
                    let ji_c = if coupled {
                        self.coupler.ji_gravity_cents(
                            midi_p,
                            self.player_note_age_sec[pid] as f64,
                            base_c as f64,
                            &live_ctx,
                        ) as f32
                    } else if is_multi_voice {
                        self.humanizer.compute_ji_pull_cents(
                            midi_p,
                            min_pitch,
                            bass_cents,
                            base_c,
                            self.chord_hold_sec,
                        )
                    } else {
                        0.0
                    };
                    let hz = self.tuning.note_to_hz(midi_p, base_c + vib_c + ji_c);
                    self.voices[pid].set_pitch_hz(hz);
                }
            }

            // 4. Sum per-player mono voices into stereo stage bus (with per-player body/timbre tilt)
            let lp_alpha = 1.0 - (-core::f32::consts::TAU * 1200.0 / self.sample_rate).exp();
            for s in 0..chunk {
                let mut sum_l = 0.0_f32;
                let mut sum_r = 0.0_f32;
                for pid in 0..self.voices.len() {
                    let raw = self.voices[pid].next_sample(self.sample_rate)
                        * self.player_gain_scale[pid]
                        * self.player_bow_gain[pid];
                    // 1-pole spectral tilt filter decorrelating unison players' body timbre
                    let tilt = self.humanizer.player_timbre_tilt(pid) * 0.22;
                    let sample = if tilt.abs() > 1e-6 {
                        let lp = &mut self.player_tilt_lp[pid];
                        *lp += lp_alpha * (raw - *lp);
                        let hp = raw - *lp;
                        raw + tilt * (hp - *lp)
                    } else {
                        raw
                    };
                    let (gl, gr, _) = self.stage.player_spatial_params(pid);
                    sum_l += sample * gl;
                    sum_r += sample * gr;
                }
                out_l[i + s] = sum_l;
                out_r[i + s] = sum_r;
            }

            self.clock_sec += chunk as f64 * dt_sec;
            i += chunk;
        }
    }

    fn apply_chord_frame(&mut self, frame: coalescer::ChordFrame) {
        if !frame.added.is_empty() || !frame.removed.is_empty() {
            self.chord_hold_sec = 0.0;
        }
        let assignments = self
            .solver
            .solve(&frame.active_pitches, frame.is_legato, frame.flush_time_sec);

        for a in assignments {
            match a {
                PlayerAssignment::NoteOn {
                    player_id,
                    pitch,
                    velocity,
                } => {
                    if player_id >= self.voices.len() {
                        continue;
                    }
                    let dyn_t = self.dynamics.on_note_on(velocity);
                    let hum = self.humanizer.sample_note_dynamic(
                        player_id,
                        velocity,
                        false,
                        dyn_t.attack_ms,
                    );
                    let (_, _, prop_ms) = self.stage.player_spatial_params(player_id);
                    let delay_sec = ((hum.onset_delay_ms + prop_ms) * 0.001) as f64;
                    let hz = self.tuning.note_to_hz(pitch, hum.pitch_offset_cents);
                    self.delayed_queue.push(DelayedTrigger {
                        fire_time_sec: self.clock_sec + delay_sec,
                        player_id,
                        pitch,
                        freq_hz: hz,
                        velocity: velocity as f32 / 127.0,
                        expression: (dyn_t.expression + dyn_t.attack_accent).min(1.0),
                        attack_ms: dyn_t.attack_ms,
                        is_legato: false,
                        gain_scale: hum.gain_scale,
                        static_detune_cents: hum.pitch_offset_cents,
                    });
                }
                PlayerAssignment::LegatoTo {
                    player_id,
                    pitch,
                    velocity,
                } => {
                    if player_id >= self.voices.len() {
                        continue;
                    }
                    let dyn_t = self.dynamics.on_note_on(velocity);
                    let hum = self.humanizer.sample_note_dynamic(
                        player_id,
                        velocity,
                        true,
                        dyn_t.attack_ms,
                    );
                    let delay_sec = (hum.onset_delay_ms * 0.001) as f64;
                    let hz = self.tuning.note_to_hz(pitch, hum.pitch_offset_cents);
                    self.delayed_queue.push(DelayedTrigger {
                        fire_time_sec: self.clock_sec + delay_sec,
                        player_id,
                        pitch,
                        freq_hz: hz,
                        velocity: velocity as f32 / 127.0,
                        expression: dyn_t.expression,
                        attack_ms: dyn_t.attack_ms,
                        is_legato: true,
                        gain_scale: hum.gain_scale,
                        static_detune_cents: hum.pitch_offset_cents,
                    });
                }
                PlayerAssignment::Hold { .. } => {}
                PlayerAssignment::NoteOff { player_id } => {
                    if player_id < self.voices.len() {
                        self.delayed_queue.retain(|t| t.player_id != player_id);
                        self.player_pitch[player_id] = None;
                        self.player_note_age_sec[player_id] = 0.0;
                        self.player_wander_cents[player_id] = 0.0;
                        self.voices[player_id].note_off();
                    }
                }
            }
        }
    }

    fn dispatch_due_triggers(&mut self) {
        let now = self.clock_sec;
        let mut idx = 0;
        while idx < self.delayed_queue.len() {
            if self.delayed_queue[idx].fire_time_sec <= now + 1e-9 {
                let t = self.delayed_queue.swap_remove(idx);
                self.player_pitch[t.player_id] = Some(t.pitch);
                self.player_note_age_sec[t.player_id] = 0.0;
                self.player_detune_cents[t.player_id] = t.static_detune_cents;
                self.player_gain_scale[t.player_id] = t.gain_scale;
                if t.is_legato {
                    self.voices[t.player_id].legato_to(t.freq_hz, t.expression);
                } else {
                    self.voices[t.player_id].note_on(
                        t.freq_hz,
                        t.velocity,
                        t.expression,
                        t.attack_ms,
                    );
                }
            } else {
                idx += 1;
            }
        }
    }

    fn push_macros_to_voices(&mut self) {
        let targets = [
            MacroTarget::VibratoDepth,
            MacroTarget::VibratoRate,
            MacroTarget::BowPressureOrBreath,
            MacroTarget::BrightnessOrMuteWah,
            MacroTarget::GrowlOrFlutter,
            MacroTarget::HarmonicShift,
            MacroTarget::ReleaseDamping,
        ];
        for p in &self.solver.players {
            if p.player_id < self.voices.len() {
                for &tgt in &targets {
                    let mut val = self.macros.evaluate(p.group_id, tgt);
                    if tgt == MacroTarget::VibratoRate && val > 1e-6 {
                        let rate_offset =
                            (self.humanizer.player_vibrato_rate_hz(p.player_id) - 5.5) / 3.0;
                        val = (val + rate_offset * 0.35).clamp(0.0, 1.0);
                    }
                    self.voices[p.player_id].set_macro_target(tgt, val);
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use coalescer::InferredArticulation;
    use macros::{MacroRoute, ResponseCurve, SourceDelayMode};

    struct MockSineVoice {
        active: bool,
        freq_hz: f32,
        expr: f32,
        phase: f32,
        legato_count: usize,
        note_on_count: usize,
        last_action: Option<(usize, bool)>,
        vib_depth: f32,
    }

    impl MockSineVoice {
        fn new() -> Self {
            Self {
                active: false,
                freq_hz: 440.0,
                expr: 0.0,
                phase: 0.0,
                legato_count: 0,
                note_on_count: 0,
                last_action: None,
                vib_depth: 0.0,
            }
        }
    }

    impl EnsembleVoice for MockSineVoice {
        fn note_on(&mut self, freq_hz: f32, _velocity: f32, expression: f32, _attack_ms: f32) {
            self.active = true;
            self.freq_hz = freq_hz;
            self.expr = expression;
            self.note_on_count += 1;
        }
        fn legato_to(&mut self, freq_hz: f32, expression: f32) {
            self.active = true;
            self.freq_hz = freq_hz;
            self.expr = expression;
            self.legato_count += 1;
        }
        fn note_off(&mut self) {
            self.active = false;
        }
        fn set_expression(&mut self, expression: f32) {
            self.expr = expression;
        }
        fn set_pitch_hz(&mut self, freq_hz: f32) {
            self.freq_hz = freq_hz;
        }
        fn set_macro_target(&mut self, target: MacroTarget, value: f32) {
            if target == MacroTarget::VibratoDepth {
                self.vib_depth = value;
            }
        }
        fn set_action(&mut self, action_index: usize, active: bool) {
            self.last_action = Some((action_index, active));
        }
        fn next_sample(&mut self, sample_rate: f32) -> f32 {
            if !self.active {
                return 0.0;
            }
            let s = (self.phase * core::f32::consts::TAU).sin() * self.expr * 0.2;
            self.phase = (self.phase + self.freq_hz / sample_rate) % 1.0;
            s
        }
    }

    #[test]
    fn test_coalescer_chord_and_legato() {
        let mut c = InputCoalescer::new(20.0);
        c.note_on(60, 100, 0.100);
        c.note_on(64, 100, 0.108);
        c.note_on(67, 100, 0.115);
        assert!(c.poll(0.118).is_none());
        let f = c.poll(0.121).expect("chord should flush after 20 ms");
        assert_eq!(f.active_pitches, vec![(60, 100), (64, 100), (67, 100)]);
        assert!(!f.is_legato);

        // Single-note legato with overlap > 20 ms
        c.reset();
        c.note_on(60, 90, 0.0);
        let _ = c.poll(0.025).unwrap();
        c.note_on(64, 90, 0.100);
        // Old note 60 is still held past the 20 ms window -> legato!
        let f2 = c.poll(0.125).unwrap();
        assert!(f2.is_legato);

        assert_eq!(
            InputCoalescer::infer_articulation(40.0, 100),
            InferredArticulation::Spiccato
        );
        assert_eq!(
            InputCoalescer::infer_articulation(80.0, 100),
            InferredArticulation::Staccato
        );
        assert_eq!(
            InputCoalescer::infer_articulation(500.0, 80),
            InferredArticulation::Sostenuto
        );
    }

    #[test]
    fn test_voice_leading_common_tone_and_polyphony_lock() {
        let preset = EnsemblePreset::chamber_strings_med();
        let mut solver = VoiceLeadingSolver::new(preset.groups);
        // Play I: C4 E4 G4
        let a1 = solver.solve(&[(60, 100), (64, 100), (67, 100)], false, 0.0);
        assert_eq!(a1.len(), 8);
        let c4_players_1: Vec<usize> = solver
            .players
            .iter()
            .filter(|p| p.current_pitch == Some(60))
            .map(|p| p.player_id)
            .collect();
        assert!(!c4_players_1.is_empty());

        // Move to IV: C4 F4 A4 -> C4 must be held (common-tone retention!)
        let a2 = solver.solve(&[(60, 100), (65, 100), (69, 100)], false, 1.0);
        let held_c4 = a2
            .iter()
            .any(|a| matches!(a, PlayerAssignment::Hold { pitch: 60, .. }));
        assert!(held_c4, "Common tone C4 should be retained via Hold");

        // Enable Polyphony Lock on 3-note chord, then drop to 1-note melody
        solver.set_polyphony_lock(true);
        let _ = solver.solve(&[(72, 100)], false, 2.0);
        let active_count = solver
            .players
            .iter()
            .filter(|p| p.current_pitch.is_some())
            .count();
        assert!(
            active_count < 8,
            "Polyphony Lock must prevent jumping to all 8 players on a solo note (got {})",
            active_count
        );
    }

    #[test]
    fn test_dynamic_modes_separation() {
        let mut classic = DynamicTranslator::new(VelocityMode::Classic);
        classic.on_cc11(0.63);
        let c_lo = classic.on_note_on(16);
        let c_hi = classic.on_note_on(127);
        assert!(c_lo.attack_ms > 300.0 && c_hi.attack_ms < 75.0);
        assert!((c_hi.expression - c_lo.expression) < 0.15);

        let mut vel = DynamicTranslator::new(VelocityMode::Velocity);
        vel.on_cc11(0.63);
        let v_lo = vel.on_note_on(16);
        let v_hi = vel.on_note_on(127);
        assert!(
            v_hi.expression / v_lo.expression > 3.0,
            "Velocity mode should span >10 dB across vel 16..127"
        );
    }

    #[test]
    fn test_humanizer_bounds_and_zero_off() {
        let mut h = EnsembleHumanizer::new(8, 16.0, 42);
        h.human_time = 0.0;
        h.human_pitch = 0.0;
        h.human_dynamics = 0.0;
        let z = h.sample_note(0);
        assert_eq!(z.onset_delay_ms, 0.0);
        assert_eq!(z.pitch_offset_cents, 0.0);
        assert!((z.gain_scale - 1.0).abs() < 1e-6);

        h.human_time = 1.0;
        h.human_pitch = 0.5;
        h.human_dynamics = 1.0;
        for pid in 0..8 {
            let s = h.sample_note(pid);
            assert!((0.0..=16.0).contains(&s.onset_delay_ms));
            assert!((-5.0..=5.0).contains(&s.pitch_offset_cents));
            assert!(s.gain_scale > 0.8 && s.gain_scale < 1.25);
        }
    }

    #[test]
    fn test_macros_microtuning_and_stage() {
        let mut mm = MacroMatrix::default();
        mm.routes.push(MacroRoute {
            macro_index: 2,
            group_filter: Some(0),
            target: MacroTarget::GrowlOrFlutter,
            curve: ResponseCurve::Exponential,
            min_out: 0.0,
            max_out: 1.0,
        });
        assert_eq!(mm.handle_cc(23, 64), Some(2));
        let val = mm.evaluate(0, MacroTarget::GrowlOrFlutter);
        assert!(val > 0.2 && val < 0.3);

        let ji = MicroTuningConfig::just_intonation(0);
        let e4_ji = ji.note_to_hz(64, 0.0);
        let e4_et = MicroTuningConfig::default().note_to_hz(64, 0.0);
        assert!(e4_ji < e4_et, "Just major 3rd must be ~13.7 cents flatter than 12-TET");

        let mut st = StageConfig::from_layout(StageLayout::OrchestralPosition, 8);
        st.source_delay_mode = SourceDelayMode::RealDelay;
        let (gl, gr, delay) = st.player_spatial_params(0);
        assert!(gl > 0.0 && gr > 0.0 && delay > 10.0);
    }

    #[test]
    fn test_full_engine_presets_and_stereo_render() {
        // Verify all 5 built-in presets have exact player counts
        assert_eq!(EnsemblePreset::chamber_strings_med().num_players(), 8);
        assert_eq!(EnsemblePreset::orchestral_brass_full().num_players(), 16);
        assert_eq!(EnsemblePreset::cinematic_flute_pad().num_players(), 14);
        assert_eq!(EnsemblePreset::pastoral_lead().num_players(), 2);
        assert_eq!(EnsemblePreset::midnight_brass().num_players(), 6);

        let preset = EnsemblePreset::chamber_strings_med();
        let voices: Vec<MockSineVoice> = (0..8).map(|_| MockSineVoice::new()).collect();
        let mut eng = EnsembleEngine::from_preset(preset, voices, 48000.0);
        eng.control_change(CC_EXPRESSION, 110);
        eng.control_change(macros::CC_MACRO_1_VIBRATO_DEPTH, 127);
        eng.set_action(0, true);
        eng.note_on(60, 100);
        eng.note_on(64, 100);
        eng.note_on(67, 100);

        let mut l = vec![0.0_f32; 4800]; // 100 ms
        let mut r = vec![0.0_f32; 4800];
        eng.render_stereo(&mut l, &mut r);

        let peak_l = l.iter().fold(0.0_f32, |a, &b| a.max(b.abs()));
        let peak_r = r.iter().fold(0.0_f32, |a, &b| a.max(b.abs()));
        assert!(peak_l > 0.05 && peak_r > 0.05, "Stereo output must be active");
        assert_eq!(eng.voices[0].last_action, Some((0, true)));
        assert!((eng.voices[0].vib_depth - 1.0).abs() < 1e-5);
    }

    #[test]
    fn test_per_player_physical_variance_decorrelation() {
        let h = EnsembleHumanizer::new(8, 16.0, 12345);
        let mut vib_rates = Vec::new();
        let mut tilts = Vec::new();
        let mut bow_phases = Vec::new();

        for pid in 0..8 {
            let rate = h.player_vibrato_rate_hz(pid);
            let tilt = h.player_timbre_tilt(pid);
            let phase = h.player_bow_lung_phase_rad(pid);
            assert!(
                (4.8..=6.2).contains(&rate),
                "Vibrato rate {rate} Hz out of 4.8..6.2 Hz range"
            );
            assert!((-1.0..=1.0).contains(&tilt));
            assert!((0.0..core::f32::consts::TAU).contains(&phase));
            vib_rates.push(rate);
            tilts.push(tilt);
            bow_phases.push(phase);
        }

        // Verify spread and decorrelation across unison players (not clones)
        let min_r = vib_rates.iter().copied().fold(f32::INFINITY, f32::min);
        let max_r = vib_rates.iter().copied().fold(f32::NEG_INFINITY, f32::max);
        assert!(max_r - min_r > 0.7, "Expected wide vibrato rate spread across players");

        for i in 0..8 {
            for j in (i + 1)..8 {
                assert!(
                    (vib_rates[i] - vib_rates[j]).abs() > 1e-3
                        || (tilts[i] - tilts[j]).abs() > 1e-3
                        || (bow_phases[i] - bow_phases[j]).abs() > 1e-3,
                    "Players {i} and {j} must be decorrelated"
                );
            }
        }

        // Deterministic per seed
        let h2 = EnsembleHumanizer::new(8, 16.0, 12345);
        assert_eq!(h.player_vibrato_rate_hz(3), h2.player_vibrato_rate_hz(3));
        assert_eq!(h.player_timbre_tilt(3), h2.player_timbre_tilt(3));
        assert_eq!(h.player_bow_lung_phase_rad(3), h2.player_bow_lung_phase_rad(3));
    }

    #[test]
    fn test_dynamic_micro_timing_staccato_vs_legato() {
        let mut h_stacc = EnsembleHumanizer::new(8, 16.0, 999);
        let mut h_leg = EnsembleHumanizer::new(8, 16.0, 999);
        h_stacc.human_time = 0.8;
        h_leg.human_time = 0.8;

        let mut stacc_sum = 0.0_f32;
        let mut leg_sum = 0.0_f32;
        let samples = 64;
        for i in 0..samples {
            let pid = i % 8;
            // Sharp staccato / high velocity (vel=124, 58ms attack, non-legato)
            let s = h_stacc.sample_note_dynamic(pid, 124, false, 58.0);
            // Lush legato / low velocity (vel=32, 450ms attack, legato)
            let l = h_leg.sample_note_dynamic(pid, 32, true, 450.0);
            assert!((0.0..=16.0).contains(&s.onset_delay_ms));
            assert!((0.0..=16.0).contains(&l.onset_delay_ms));
            stacc_sum += s.onset_delay_ms;
            leg_sum += l.onset_delay_ms;
        }
        let stacc_mean = stacc_sum / samples as f32;
        let leg_mean = leg_sum / samples as f32;
        assert!(
            stacc_mean < leg_mean * 0.65,
            "Sharp high-vel staccato ({stacc_mean:.2} ms) must be tighter than lush low-vel legato ({leg_mean:.2} ms)"
        );
    }

    #[test]
    fn test_just_intonation_chord_pull() {
        let mut h = EnsembleHumanizer::new(8, 16.0, 77);
        h.human_pitch = 0.8;
        h.harmonic_gravity = 1.0;

        // Sustained C major triad above C4 (60): E4 (64) major 3rd, G4 (67) fifth, C5 (72) octave
        let pull_m3 = h.compute_ji_pull_cents(64, 60, 0.0, 0.0, 0.8);
        let pull_p5 = h.compute_ji_pull_cents(67, 60, 0.0, 0.0, 0.8);
        assert!(pull_m3 < -7.0, "Major 3rd should pull noticeably flat toward -13.7c (got {pull_m3})");
        assert!(pull_p5 > 0.8, "Perfect 5th should pull slightly sharp toward +1.96c (got {pull_p5})");

        // Octave player detuned -5c relative to +3c bass should be pulled up toward bass
        let pull_oct = h.compute_ji_pull_cents(72, 60, 3.0, -5.0, 0.8);
        assert!(pull_oct > 4.0, "Detuned octave should pull toward bass pitch (got {pull_oct})");

        // Unison / bass voice itself or disabled gravity -> zero pull
        assert_eq!(h.compute_ji_pull_cents(60, 60, 0.0, 0.0, 0.8), 0.0);
        h.harmonic_gravity = 0.0;
        assert_eq!(h.compute_ji_pull_cents(64, 60, 0.0, 0.0, 0.8), 0.0);
    }

    #[test]
    fn test_cross_voice_coupler_default_zero_is_bit_identical() {
        let make_engine = || {
            let preset = EnsemblePreset::chamber_strings_med();
            let voices: Vec<MockSineVoice> = (0..8).map(|_| MockSineVoice::new()).collect();
            EnsembleEngine::from_preset(preset, voices, 48000.0)
        };
        let mut eng_default = make_engine();
        let mut eng_explicit_zero = make_engine();
        assert_eq!(eng_default.cross_coupling(), 0.0);
        eng_explicit_zero.set_cross_coupling(0.0);

        for eng in [&mut eng_default, &mut eng_explicit_zero] {
            eng.control_change(CC_EXPRESSION, 100);
            eng.note_on(60, 100);
            eng.note_on(64, 100);
            eng.note_on(67, 100);
        }

        let mut l1 = vec![0.0_f32; 9600];
        let mut r1 = vec![0.0_f32; 9600];
        let mut l2 = vec![0.0_f32; 9600];
        let mut r2 = vec![0.0_f32; 9600];
        eng_default.render_stereo(&mut l1, &mut r1);
        eng_explicit_zero.render_stereo(&mut l2, &mut r2);

        for i in 0..l1.len() {
            assert_eq!(l1[i].to_bits(), l2[i].to_bits());
            assert_eq!(r1[i].to_bits(), r2[i].to_bits());
        }
    }

    #[test]
    fn test_cross_voice_coupler_humanizer_vibrato_antilock() {
        let mut h_coupled = EnsembleHumanizer::new(2, 10.0, 55);
        let mut h_uncoupled = EnsembleHumanizer::new(2, 10.0, 55);
        for pid in 0..2 {
            // Force exact identical vibrato rate & phase (worst-case synthetic lock)
            h_coupled.set_player_vibrato_rate_hz(pid, 5.5);
            h_coupled.set_player_vibrato_phase_rad(pid, 0.0);
            h_uncoupled.set_player_vibrato_rate_hz(pid, 5.5);
            h_uncoupled.set_player_vibrato_phase_rad(pid, 0.0);
        }

        let coupler_on = CrossVoiceCoupler::new(1.0);
        let coupler_off = CrossVoiceCoupler::new(0.0);
        let dt = 64.0_f32 / 48000.0;

        let mut coh_on = 0.0_f64;
        let mut coh_off = 0.0_f64;
        let steps = 1500; // 2.0 seconds

        for _ in 0..steps {
            let mut b_on = EnsembleContextBuilder::new();
            let mut b_off = EnsembleContextBuilder::new();
            for pid in 0..2 {
                b_on.push(
                    Some(69),
                    0.0,
                    h_coupled.player_vibrato_phase_rad(pid) as f64,
                    h_coupled.is_player_reversing(pid),
                );
                b_off.push(
                    Some(69),
                    0.0,
                    h_uncoupled.player_vibrato_phase_rad(pid) as f64,
                    h_uncoupled.is_player_reversing(pid),
                );
            }
            let ctx_on = b_on.finish();
            let ctx_off = b_off.finish();

            for pid in 0..2 {
                let _ = h_coupled.step_vibrato_and_bow_coupled(pid, dt, 0.8, &coupler_on, &ctx_on);
                let _ = h_uncoupled.step_vibrato_and_bow_coupled(pid, dt, 0.8, &coupler_off, &ctx_off);
            }
            let d_on = (h_coupled.player_vibrato_phase_rad(0)
                - h_coupled.player_vibrato_phase_rad(1)) as f64;
            let d_off = (h_uncoupled.player_vibrato_phase_rad(0)
                - h_uncoupled.player_vibrato_phase_rad(1)) as f64;
            coh_on += (0.5 * d_on).cos().abs();
            coh_off += (0.5 * d_off).cos().abs();
        }

        let mean_on = coh_on / steps as f64;
        let mean_off = coh_off / steps as f64;
        assert!(mean_off > 0.99, "uncoupled identical oscillators stay locked: {mean_off}");
        assert!(
            mean_on < 0.35,
            "CrossVoiceCoupler must reduce mean pairwise vibrato coherence < 0.35, got {mean_on}"
        );
    }

    #[test]
    fn test_cross_voice_coupler_humanizer_4_player_bow_stagger() {
        let mut h = EnsembleHumanizer::new(4, 16.0, 88);
        for pid in 0..4 {
            // Force exact synchronized bow cycle across all 4 section players
            h.set_player_bow_lung_phase_rad(pid, 0.0);
            h.set_player_bow_lung_rate_hz(pid, 0.55);
        }

        let coupler = CrossVoiceCoupler::new(1.0);
        let dt = 0.005_f32;
        let mut min_rms = f32::INFINITY;
        let mut max_simul_rev = 0usize;
        let mut rev_counts = [0usize; 4];
        let mut prev_rev = [false; 4];

        for _ in 0..800 {
            // 4.0 seconds
            let mut b = EnsembleContextBuilder::new();
            for pid in 0..4 {
                b.push(
                    Some(67),
                    0.0,
                    h.player_vibrato_phase_rad(pid) as f64,
                    h.is_player_reversing(pid),
                );
            }
            let mut ctx = b.finish();
            let mut sq = 0.0_f32;
            let mut simul = 0usize;

            for pid in 0..4 {
                let was_rev = h.is_player_reversing(pid);
                let (_, gain) = h.step_vibrato_and_bow_coupled(pid, dt, 0.5, &coupler, &ctx);
                let now_rev = h.is_player_reversing(pid);
                if !was_rev && now_rev {
                    ctx.active_breaths_or_reversals =
                        ctx.active_breaths_or_reversals.saturating_add(1);
                } else if was_rev && !now_rev {
                    ctx.active_breaths_or_reversals =
                        ctx.active_breaths_or_reversals.saturating_sub(1);
                }
                if now_rev {
                    simul += 1;
                    if !prev_rev[pid] {
                        rev_counts[pid] += 1;
                    }
                }
                prev_rev[pid] = now_rev;
                sq += gain * gain;
            }
            min_rms = min_rms.min((sq / 4.0).sqrt());
            max_simul_rev = max_simul_rev.max(simul);
        }

        for (pid, &cnt) in rev_counts.iter().enumerate() {
            assert!(cnt >= 1, "player {pid} should execute bow reversals, got {cnt}");
        }
        assert!(
            max_simul_rev <= 1,
            "staggered 4-player section should never coast together, max_simul={max_simul_rev}"
        );
        assert!(
            min_rms > 0.78,
            "combined 4-player section RMS should never dip together, min_rms={min_rms}"
        );
    }

    #[test]
    fn test_cross_voice_coupler_engine_ji_major_third_and_fast_passage_guard() {
        let preset = EnsemblePreset::chamber_strings_med();
        let voices: Vec<MockSineVoice> = (0..8).map(|_| MockSineVoice::new()).collect();
        let mut eng = EnsembleEngine::from_preset(preset, voices, 48000.0);
        // Zero random pitch/time scatter so voice pitch directly reflects 5-limit JI gravity
        eng.humanizer.human_pitch = 0.0;
        eng.humanizer.human_time = 0.0;
        eng.set_cross_coupling(1.0);
        eng.control_change(CC_EXPRESSION, 100);

        // C4 (60), E4 (64), G4 (67) triad
        eng.note_on(60, 100);
        eng.note_on(64, 100);
        eng.note_on(67, 100);

        // Render 80 ms (< 120 ms note-age threshold after 20 ms coalescer window -> ~60 ms note age)
        let mut l = vec![0.0_f32; 3840];
        let mut r = vec![0.0_f32; 3840];
        eng.render_stereo(&mut l, &mut r);

        let ctx = eng.ensemble_context();
        assert!(ctx.active_count >= 3, "expected >= 3 active voices, got {}", ctx.active_count);
        assert_eq!(ctx.bass_midi, Some(60), "lowest voice should be C4 (60)");

        let e4_pid = eng
            .player_pitch
            .iter()
            .position(|&p| p == Some(64))
            .expect("E4 must be assigned to a voice");
        let e4_et_hz = eng.tuning.note_to_hz(64, 0.0);
        let fast_cents = 1200.0 * (eng.voices[e4_pid].freq_hz / e4_et_hz).log2();
        assert!(
            fast_cents.abs() < 0.05,
            "fast passage (< 120 ms) must stay at 12-TET without JI pitch glitch, got {fast_cents}c"
        );

        // Sustain another 1.0 second -> E4 should smoothly pull to pure 5:4 (-13.69 cents)
        let mut l_sus = vec![0.0_f32; 48000];
        let mut r_sus = vec![0.0_f32; 48000];
        eng.render_stereo(&mut l_sus, &mut r_sus);

        let sustained_cents = 1200.0 * (eng.voices[e4_pid].freq_hz / e4_et_hz).log2();
        assert!(
            (sustained_cents - (-13.686_f32)).abs() < 0.8,
            "sustained E4 major 3rd must pull toward -13.7c pure 5:4 ratio, got {sustained_cents}c"
        );
    }
}
