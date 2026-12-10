//! Real-time MIDI voice manager & SYMP integration entry point (`StringsSynth`).
//!
//! Supports:
//!   - `PolyphonyMode::MonoStringCrossing` (SWAM-style legato/portamento stack
//!     with velocity-mapped portamento speed and dual-string crossing overlap)
//!   - `PolyphonyMode::AutoPoly` (simultaneous double-stops & divisi chords)
//!   - Sustain pedal (CC64), All Notes Off / Panic (CC120/CC123), Pitch Bend
//!   - Full SWAM-compatible CC surface (CC1, CC7, CC11, CC20-30)

use crate::instrument::{ControlSpec, PmsInstrument};
use crate::bowed_string::{
    Articulation, BowLift, HarmonicsMode, InstrumentKind, MicroTuningPreset, ViolinParams,
};
use crate::violin::ViolinEnsemble;
use crate::wear::Wear;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PolyphonyMode {
    /// Monophonic legato with last-note priority and velocity-mapped portamento.
    MonoStringCrossing,
    /// Polyphonic divisi / double-stop chord distribution across section players.
    AutoPoly,
}

pub struct StringsSynth {
    ensemble: ViolinEnsemble,
    pub polyphony: PolyphonyMode,
    pub pitch_bend_range: f64,
    held_notes: Vec<u8>,
    sustained_notes: Vec<u8>,
    sustain_down: bool,
}

impl StringsSynth {
    pub fn new(kind: InstrumentKind, sample_rate: f64, num_players: usize, seed: u64) -> Self {
        Self {
            ensemble: ViolinEnsemble::new(kind, sample_rate, num_players, seed),
            polyphony: PolyphonyMode::MonoStringCrossing,
            pitch_bend_range: 2.0,
            held_notes: Vec::with_capacity(16),
            sustained_notes: Vec::with_capacity(16),
            sustain_down: false,
        }
    }

    pub fn params(&self) -> &ViolinParams {
        &self.ensemble.params
    }

    pub fn params_mut(&mut self) -> &mut ViolinParams {
        &mut self.ensemble.params
    }

    pub fn set_micro_tuning(&mut self, preset: MicroTuningPreset) {
        self.ensemble.params.micro_tuning_cents = preset.cents();
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.05, 1.0);
        let was_sounding = !self.held_notes.is_empty() || !self.sustained_notes.is_empty();

        self.sustained_notes.retain(|&n| n != note);
        self.held_notes.retain(|&n| n != note);
        self.held_notes.push(note);

        match self.polyphony {
            PolyphonyMode::MonoStringCrossing => {
                if was_sounding && self.ensemble.params.articulation != Articulation::Pizzicato {
                    // SWAM-style velocity-mapped portamento: low vel -> expressive glide,
                    // high vel -> crisp 10 ms finger drop / string crossing.
                    self.ensemble.params.portamento_ms = 10.0 + (1.0 - vel).powf(1.6) * 85.0;
                    self.ensemble.glide_to(note as f64);
                } else {
                    self.ensemble.note_on(note as f64, vel);
                }
            }
            PolyphonyMode::AutoPoly => {
                let active: Vec<f64> = self.all_active_notes().into_iter().map(|n| n as f64).collect();
                if active.len() <= 1 {
                    self.ensemble.note_on(note as f64, vel);
                } else {
                    self.ensemble.chord_on(&active, vel);
                }
            }
        }
    }

    pub fn note_off(&mut self, note: u8) {
        self.held_notes.retain(|&n| n != note);
        if self.sustain_down {
            if !self.sustained_notes.contains(&note) {
                self.sustained_notes.push(note);
            }
            return;
        }
        self.refresh_after_release();
    }

    fn refresh_after_release(&mut self) {
        let active = self.all_active_notes();
        if active.is_empty() {
            self.ensemble.note_off();
            return;
        }
        match self.polyphony {
            PolyphonyMode::MonoStringCrossing => {
                if let Some(&last) = active.last() {
                    self.ensemble.params.portamento_ms = 12.0;
                    self.ensemble.glide_to(last as f64);
                }
            }
            PolyphonyMode::AutoPoly => {
                let notes: Vec<f64> = active.into_iter().map(|n| n as f64).collect();
                self.ensemble.chord_on(&notes, 0.78);
            }
        }
    }

    fn all_active_notes(&self) -> Vec<u8> {
        let mut out = self.sustained_notes.clone();
        for &n in &self.held_notes {
            if !out.contains(&n) {
                out.push(n);
            }
        }
        out
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let norm = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            1 => self.ensemble.params.vibrato_depth = norm * 28.0,
            7 => self.ensemble.params.volume = 0.05 + norm * 1.15,
            11 => self.ensemble.params.expression = norm,
            20 => self.ensemble.params.bow_position = 0.28 - norm * 0.22, // 0=sul tasto, 127=sul ponticello
            21 => self.ensemble.params.bow_pressure = norm,
            22 => self.ensemble.params.sordino = norm,
            24 => self.ensemble.params.tremolo_depth = norm,
            25 => {
                self.ensemble.params.harmonics = if value < 43 {
                    HarmonicsMode::Off
                } else if value < 85 {
                    HarmonicsMode::Octave
                } else {
                    HarmonicsMode::Twelfth
                };
            }
            27 => {
                self.ensemble.params.articulation = if value >= 64 {
                    Articulation::Pizzicato
                } else {
                    Articulation::Arco
                };
            }
            28 => self.ensemble.params.alt_fingering = if value < 43 { 0 } else if value < 85 { 1 } else { 2 },
            29 => {
                self.ensemble.params.bow_lift = if value >= 64 {
                    BowLift::OnString
                } else {
                    BowLift::OffString
                };
            }
            30 => {
                self.ensemble.params.manual_bowing = true;
                self.ensemble.params.manual_bow_pos = norm;
            }
            64 => {
                let down = value >= 64;
                if self.sustain_down && !down {
                    self.sustain_down = false;
                    self.sustained_notes.clear();
                    self.refresh_after_release();
                } else {
                    self.sustain_down = down;
                }
            }
            120 | 123 => self.panic(),
            _ => {}
        }
    }

    pub fn pitch_bend(&mut self, value_14bit: u16) {
        let centered = ((value_14bit.min(16383) as f64) - 8192.0) / 8192.0;
        self.ensemble.params.pitch_bend = centered * self.pitch_bend_range;
    }

    pub fn panic(&mut self) {
        self.held_notes.clear();
        self.sustained_notes.clear();
        self.sustain_down = false;
        self.ensemble.note_off();
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        self.ensemble.render_stereo(out_l, out_r);
    }
}

// ---------------------------------------------------------------------------
// Suite interface
// ---------------------------------------------------------------------------

pub static CONTROLS: &[ControlSpec] = &[];

impl PmsInstrument for StringsSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        StringsSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        StringsSynth::note_off(self, note);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        StringsSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        StringsSynth::pitch_bend(self, value_14bit);
    }
    fn set_bend_range(&mut self, semitones: f64) {
        self.pitch_bend_range = semitones;
    }
    fn controls(&self) -> &'static [ControlSpec] {
        CONTROLS
    }
    fn set_control(&mut self, _id: &str, _norm: f64) -> bool {
        false
    }
    fn get_control(&self, _id: &str) -> Option<f64> {
        None
    }
    fn set_wear(&mut self, _wear: Wear) {}
    fn wear(&self) -> Wear {
        Wear::default()
    }
    fn set_tuning_hz(&mut self, a4: f64) {
        self.ensemble.params.tuning_hz = a4;
    }
    fn set_micro_tuning(&mut self, cents: [f64; 12]) {
        self.ensemble.params.micro_tuning_cents = cents;
    }
    fn panic(&mut self) {
        StringsSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        out_l.fill(0.0);
        out_r.fill(0.0);
        self.render_stereo(out_l, out_r);
    }
}
