//! MIDI player for the bowed strings (`StringsSynth`): note logic (mono legato,
//! double stops, divisi), the SWAM-compatible CC surface, the control table,
//! per-note expression (MPE) and wear.
//!
//! CC map (measured on SWAM Solo Strings 3): 1 vibrato depth, 7 volume, 10 angle,
//! 11 expression (bow speed; the `dynamics` control is a trim on it), 19 vibrato rate, 21 harmonics (off / octave / twelfth / double
//! octave), 22 bow pressure (64 = neutral), 24 bow position (0 tasto .. 64 .. 127
//! ponticello), 25 tremolo (0 = off, then speed), 27 arco / pizzicato / col legno,
//! 28 sordino. CCs 20, 23, 26, 29 and 30 do nothing audible on a held note in the
//! reference; they carry vibrato onset, portamento time, bow lift, string choice
//! and attack, which only act at note boundaries.

use crate::bowed_string::{
    Articulation, BowLift, HarmonicsMode, InstrumentKind, MicroTuningPreset, ViolinParams,
};
use crate::instrument::{ControlGroup as G, ControlSpec, PmsInstrument};
use crate::violin::ViolinEnsemble;
use crate::wear::Wear;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PolyphonyMode {
    /// Monophonic legato with last-note priority and velocity-mapped portamento.
    MonoStringCrossing,
    /// Double stops (solo) / divisi (section): every held note sounds.
    AutoPoly,
}

const MAX_HELD: usize = 16;

#[derive(Clone, Copy, PartialEq)]
enum C {
    Expression,
    VibratoDepth,
    VibratoRate,
    VibratoOnset,
    Harmonics,
    BowPressure,
    PortamentoTime,
    BowPosition,
    Tremolo,
    BowLift,
    Articulation,
    Sordino,
    StringChoice,
    Attack,
    Volume,
    Angle,
    Room,
    RoomSize,
    Distance,
    MicSpread,
    BowNoise,
    BowUnsteady,
    BowCatch,
    Accent,
    Bounce,
    Sympathetic,
    Brightness,
    Fullness,
    FingerDamping,
    Polyphony,
    SectionSize,
    SectionSpread,
    Humanize,
}

const N_CTL: usize = 33;

const fn c(id: &'static str, name: &'static str, g: G, cc: u8) -> ControlSpec {
    ControlSpec::new(id, name, g, Some(cc))
}

/// Order is the NRPN number: only ever append. The last three are section-only.
pub static CONTROLS: &[ControlSpec] = &[
    ControlSpec::new("dynamics", "Dynamics trim on CC11 expression (bow speed)", G::Performance, None),
    c("vibrato_depth", "Vibrato depth", G::Performance, 1),
    c("vibrato_rate", "Vibrato rate", G::Performance, 19),
    c("vibrato_onset", "Vibrato onset time", G::Performance, 20),
    c("harmonics", "Harmonics: off / octave / twelfth / double octave", G::Excitation, 21),
    ControlSpec::bipolar("bow_pressure", "Bow pressure", G::Excitation, Some(22)),
    c("portamento_time", "Portamento time", G::Performance, 23),
    ControlSpec::bipolar("bow_position", "Bow position: sul tasto .. sul ponticello", G::Excitation, Some(24)),
    c("tremolo", "Tremolo: off, then speed", G::Excitation, 25),
    c("bow_lift", "Release: bow lifts off / stops on the string", G::Excitation, 26),
    c("articulation", "Arco / pizzicato / col legno", G::Excitation, 27),
    c("sordino", "Sordino (mass on the bridge)", G::Resonator, 28),
    c("string_choice", "String choice: highest / one lower / two lower", G::Mechanics, 29),
    c("attack", "Attack: soft .. biting", G::Excitation, 30),
    c("volume", "Volume", G::Performance, 7),
    ControlSpec::bipolar("angle", "Stage angle", G::Space, Some(10)),
    c("room", "Room amount", G::Space, 91),
    c("room_size", "Room size", G::Space, 89),
    c("distance", "Microphone distance", G::Space, 90),
    c("mic_spread", "Microphone spread", G::Space, 93),
    c("bow_noise", "Rosin noise", G::Excitation, 14),
    c("bow_unsteady", "Bow speed / pressure / position unsteadiness", G::Excitation, 15),
    c("bow_catch", "Bow catch and finger noise", G::Excitation, 16),
    c("accent", "Velocity accent", G::Performance, 17),
    c("bounce", "Thrown bow (spiccato)", G::Excitation, 18),
    c("sympathetic", "Sympathetic open strings", G::Resonator, 12),
    c("brightness", "String brightness", G::Resonator, 74),
    c("fullness", "Body fullness", G::Resonator, 71),
    c("finger_damping", "Left-hand finger firmness", G::Mechanics, 13),
    c("polyphony", "Mono legato / double stops, divisi", G::Performance, 31),
    c("section_size", "Section size", G::Mechanics, 85),
    c("section_spread", "Section stage width", G::Space, 86),
    c("humanize", "Section timing and intonation scatter", G::Mechanics, 87),
];

const SOLO_CONTROLS: usize = 30;

pub struct StringsSynth {
    ensemble: ViolinEnsemble,
    pub polyphony: PolyphonyMode,
    pub pitch_bend_range: f64,
    ctl: [f64; N_CTL],
    held: [(u8, u8); MAX_HELD],
    n_held: usize,
    sustained: [u8; MAX_HELD],
    n_sustained: usize,
    sustain_down: bool,
    last_velocity: f64,
    note_bend: [f32; 128],
    note_pressure: [f32; 128],
    note_timbre: [f32; 128],
    channel_pressure: f64,
    /// CC11, 0..1.
    cc11: f64,
    wear: Wear,
}

impl StringsSynth {
    pub fn new(kind: InstrumentKind, sample_rate: f64, num_players: usize, seed: u64) -> Self {
        let ensemble = ViolinEnsemble::new(kind, sample_rate, num_players, seed);
        let section = ensemble.is_section();
        let mut s = Self {
            ensemble,
            polyphony: if section { PolyphonyMode::AutoPoly } else { PolyphonyMode::MonoStringCrossing },
            pitch_bend_range: 2.0,
            ctl: [0.0; N_CTL],
            held: [(0, 0); MAX_HELD],
            n_held: 0,
            sustained: [0; MAX_HELD],
            n_sustained: 0,
            sustain_down: false,
            last_velocity: 0.8,
            note_bend: [0.0; 128],
            note_pressure: [0.0; 128],
            note_timbre: [0.5; 128],
            channel_pressure: 0.0,
            cc11: 96.0 / 127.0,
            wear: Wear::default(),
        };
        let d = |x: C| -> f64 {
            match x {
                C::VibratoDepth | C::Harmonics | C::Tremolo | C::BowLift | C::Articulation | C::Sordino | C::StringChoice | C::Bounce => 0.0,
                C::VibratoRate => 0.425,
                C::PortamentoTime => 0.35,
                C::Distance => 0.3,
                C::MicSpread => 0.7,
                C::BowUnsteady => 0.25,
                C::Polyphony => {
                    if section {
                        1.0
                    } else {
                        0.0
                    }
                }
                C::SectionSize | C::Volume => 1.0,
                _ => 0.5,
            }
        };
        for i in 0..N_CTL {
            s.ctl[i] = d(ALL[i]);
            s.apply(ALL[i]);
        }
        s
    }

    pub fn params(&self) -> &ViolinParams {
        &self.ensemble.params
    }

    pub fn params_mut(&mut self) -> &mut ViolinParams {
        &mut self.ensemble.params
    }

    pub fn ensemble_mut(&mut self) -> &mut ViolinEnsemble {
        &mut self.ensemble
    }

    pub fn set_micro_tuning(&mut self, preset: MicroTuningPreset) {
        self.ensemble.params.micro_tuning_cents = preset.cents();
    }

    fn n_controls(&self) -> usize {
        if self.ensemble.is_section() {
            N_CTL
        } else {
            SOLO_CONTROLS
        }
    }

    /// Push one normalized control into the physical parameters.
    fn apply(&mut self, which: C) {
        let v = self.ctl[which as usize];
        let zone = |v: f64, n: usize| ((v * 127.0).round() as usize * n / 128).min(n - 1);
        let e = &mut self.ensemble;
        let p = &mut e.params;
        match which {
            C::Expression => {
                let e = (self.cc11 * 4f64.powf(v - 0.5)).min(1.0);
                p.expression = e + (1.0 - e) * 0.5 * self.channel_pressure;
            }
            C::VibratoDepth => p.vibrato_depth = 40.0 * v,
            C::VibratoRate => p.vibrato_rate = 4.0 + 4.0 * v,
            C::VibratoOnset => p.vibrato_onset = 0.01 * 100f64.powf(v),
            C::Harmonics => {
                p.harmonics = [HarmonicsMode::Off, HarmonicsMode::Octave, HarmonicsMode::Twelfth, HarmonicsMode::DoubleOctave][zone(v, 4)]
            }
            C::BowPressure => p.bow_pressure = v,
            C::PortamentoTime => p.portamento_ms = 4.0 * 40f64.powf(v),
            C::BowPosition => p.bow_position = 0.11 * 0.4f64.powf(2.0 * v - 1.0),
            C::Tremolo => {
                p.tremolo_depth = if v > 0.02 { 1.0 } else { 0.0 };
                p.tremolo_rate = 5.0 + 7.2 * (v / 0.7).min(1.0);
            }
            C::BowLift => p.bow_lift = if v >= 0.5 { BowLift::OnString } else { BowLift::OffString },
            C::Articulation => p.articulation = [Articulation::Arco, Articulation::Pizzicato, Articulation::ColLegno][zone(v, 3)],
            C::Sordino => p.sordino = v,
            C::StringChoice => p.alt_fingering = zone(v, 3) as i8,
            C::Attack => p.attack = v,
            C::Volume => p.volume = v.powi(3),
            C::Angle => p.source_angle = 2.0 * v - 1.0,
            C::Room => p.ambience = v,
            C::RoomSize => p.room_size = 0.85 * 2.4f64.powf(v - 0.5),
            C::Distance => p.source_distance = v,
            C::MicSpread => p.mic_spread = v,
            C::BowNoise => p.bow_noise = v,
            C::BowUnsteady => p.bow_unsteady = v,
            C::BowCatch => p.bow_catch = v,
            C::Accent => p.accent = v,
            C::Bounce => p.bounce = v,
            C::Sympathetic => p.sympathetic = v,
            C::Brightness => p.brightness = v,
            C::Fullness => p.fullness = v,
            C::FingerDamping => p.finger_damping = v,
            C::Polyphony => {
                let m = if v >= 0.5 { PolyphonyMode::AutoPoly } else { PolyphonyMode::MonoStringCrossing };
                if m != self.polyphony {
                    self.polyphony = m;
                    self.refresh(true);
                }
            }
            C::SectionSize => {
                let n = e.num_players();
                let k = (1.0 + v * (n as f64 - 1.0)).round() as usize;
                if k != e.active_players {
                    e.active_players = k;
                    e.seat_players();
                    self.refresh(true);
                }
            }
            C::SectionSpread => e.spread = v,
            C::Humanize => {
                e.humanize = v;
                e.seat_players();
            }
        }
    }

    fn index_of(&self, id: &str) -> Option<usize> {
        CONTROLS[..self.n_controls()].iter().position(|c| c.id == id)
    }

    fn sounding(&self, buf: &mut [u8; 2 * MAX_HELD]) -> usize {
        let mut n = 0;
        for &x in &self.sustained[..self.n_sustained] {
            buf[n] = x;
            n += 1;
        }
        for &(x, _) in &self.held[..self.n_held] {
            if !buf[..n].contains(&x) {
                buf[n] = x;
                n += 1;
            }
        }
        n
    }

    /// Hand the notes that should sound to the players.
    fn refresh(&mut self, legato: bool) {
        let mut buf = [0u8; 2 * MAX_HELD];
        let n = self.sounding(&mut buf);
        if n == 0 {
            self.ensemble.note_off();
            return;
        }
        let vel = self.last_velocity;
        match self.polyphony {
            PolyphonyMode::MonoStringCrossing => self.ensemble.set_notes(&buf[n - 1..n], vel, legato),
            PolyphonyMode::AutoPoly => self.ensemble.set_notes(&buf[n.saturating_sub(8)..n], vel, legato),
        }
        for &x in &buf[..n] {
            self.push_note_mod(x);
        }
    }

    fn push_note_mod(&mut self, note: u8) {
        let i = note as usize & 127;
        self.ensemble.set_note_mod(note, self.note_bend[i] as f64, 0.5 * self.note_pressure[i] as f64, (0.5 - self.note_timbre[i] as f64) * 0.1);
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let note = note & 127;
        let vel = (velocity as f64 / 127.0).clamp(0.02, 1.0);
        let was_sounding = self.n_held > 0 || self.n_sustained > 0;
        self.remove_sustained(note);
        self.remove_held(note);
        if self.n_held == MAX_HELD {
            self.held.copy_within(1.., 0);
            self.n_held -= 1;
        }
        self.held[self.n_held] = (note, velocity);
        self.n_held += 1;
        self.last_velocity = vel;
        if was_sounding && self.polyphony == PolyphonyMode::MonoStringCrossing {
            // Legato: a soft key glides, a hard key drops the finger.
            let base = 4.0 * 40f64.powf(self.ctl[C::PortamentoTime as usize]);
            self.ensemble.params.portamento_ms = base * (0.35 + 6.0 * (1.0 - vel).powf(1.6));
        }
        self.refresh(was_sounding);
    }

    fn remove_held(&mut self, note: u8) {
        if let Some(i) = self.held[..self.n_held].iter().position(|h| h.0 == note) {
            self.held.copy_within(i + 1..self.n_held, i);
            self.n_held -= 1;
        }
    }

    fn remove_sustained(&mut self, note: u8) {
        if let Some(i) = self.sustained[..self.n_sustained].iter().position(|&h| h == note) {
            self.sustained.copy_within(i + 1..self.n_sustained, i);
            self.n_sustained -= 1;
        }
    }

    pub fn note_off(&mut self, note: u8) {
        self.release(note, 64);
    }

    fn release(&mut self, note: u8, velocity: u8) {
        let note = note & 127;
        let was = self.held[..self.n_held].iter().any(|h| h.0 == note);
        self.remove_held(note);
        if self.sustain_down {
            if was && !self.sustained[..self.n_sustained].contains(&note) && self.n_sustained < MAX_HELD {
                self.sustained[self.n_sustained] = note;
                self.n_sustained += 1;
            }
            return;
        }
        if !was {
            return;
        }
        if self.n_held == 0 && self.n_sustained == 0 {
            self.ensemble.note_off_velocity(velocity as f64 / 127.0);
        } else {
            self.ensemble.params.portamento_ms = 4.0 * 40f64.powf(self.ctl[C::PortamentoTime as usize]);
            self.refresh(true);
        }
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let norm = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            64 => {
                let down = value >= 64;
                if self.sustain_down && !down {
                    self.sustain_down = false;
                    self.n_sustained = 0;
                    if self.n_held == 0 {
                        self.ensemble.note_off();
                    } else {
                        self.refresh(true);
                    }
                } else {
                    self.sustain_down = down;
                }
            }
            5 => self.set_index(C::PortamentoTime as usize, norm),
            11 => {
                self.cc11 = norm;
                self.apply(C::Expression);
            }
            120 | 123 => self.panic(),
            _ => {
                if let Some(i) = CONTROLS[..self.n_controls()].iter().position(|c| c.cc == Some(cc)) {
                    self.set_index(i, norm);
                }
            }
        }
    }

    fn set_index(&mut self, i: usize, norm: f64) {
        self.ctl[i] = norm.clamp(0.0, 1.0);
        self.apply(ALL[i]);
    }

    pub fn pitch_bend(&mut self, value_14bit: u16) {
        let centered = ((value_14bit.min(16383) as f64) - 8192.0) / 8192.0;
        self.ensemble.params.pitch_bend = centered * self.pitch_bend_range;
    }

    pub fn panic(&mut self) {
        self.n_held = 0;
        self.n_sustained = 0;
        self.sustain_down = false;
        self.ensemble.panic();
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        self.ensemble.render_stereo(out_l, out_r);
    }
}

const ALL: [C; N_CTL] = [
    C::Expression,
    C::VibratoDepth,
    C::VibratoRate,
    C::VibratoOnset,
    C::Harmonics,
    C::BowPressure,
    C::PortamentoTime,
    C::BowPosition,
    C::Tremolo,
    C::BowLift,
    C::Articulation,
    C::Sordino,
    C::StringChoice,
    C::Attack,
    C::Volume,
    C::Angle,
    C::Room,
    C::RoomSize,
    C::Distance,
    C::MicSpread,
    C::BowNoise,
    C::BowUnsteady,
    C::BowCatch,
    C::Accent,
    C::Bounce,
    C::Sympathetic,
    C::Brightness,
    C::Fullness,
    C::FingerDamping,
    C::Polyphony,
    C::SectionSize,
    C::SectionSpread,
    C::Humanize,
];

// ---------------------------------------------------------------------------
// Suite interface
// ---------------------------------------------------------------------------

impl PmsInstrument for StringsSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        StringsSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        StringsSynth::note_off(self, note);
    }
    fn note_off_velocity(&mut self, note: u8, velocity: u8) {
        self.release(note, velocity);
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
    /// Channel aftertouch leans into the bow: a swell on top of CC11.
    fn channel_pressure(&mut self, v: f64) {
        self.channel_pressure = v.clamp(0.0, 1.0);
        self.apply(C::Expression);
    }
    /// Poly aftertouch presses the bow harder on that note's string.
    fn poly_pressure(&mut self, note: u8, v: f64) {
        self.note_pressure[note as usize & 127] = v.clamp(0.0, 1.0) as f32;
        self.push_note_mod(note);
    }
    fn note_bend(&mut self, note: u8, semitones: f64) {
        self.note_bend[note as usize & 127] = semitones as f32;
        self.push_note_mod(note);
    }
    /// MPE timbre moves that note's bow toward the bridge (bright) or the fingerboard.
    fn note_timbre(&mut self, note: u8, v: f64) {
        self.note_timbre[note as usize & 127] = v.clamp(0.0, 1.0) as f32;
        self.push_note_mod(note);
    }
    fn controls(&self) -> &'static [ControlSpec] {
        &CONTROLS[..self.n_controls()]
    }
    fn set_control(&mut self, id: &str, norm: f64) -> bool {
        match self.index_of(id) {
            Some(i) => {
                self.set_index(i, norm);
                true
            }
            None => false,
        }
    }
    fn get_control(&self, id: &str) -> Option<f64> {
        self.index_of(id).map(|i| self.ctl[i])
    }
    fn set_wear(&mut self, wear: Wear) {
        self.wear = wear;
        self.ensemble.set_wear(wear);
    }
    fn wear(&self) -> Wear {
        self.wear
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
        self.render_stereo(out_l, out_r);
    }
}
