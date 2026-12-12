//! PMS voice family: a physically modelled solo voice and SATB choir.
//!
//! The sound engine is a fork of Peter Eastman's Chorus Ex Machina (LGPL-2.1-or-later,
//! <https://github.com/peastman/ChorusExMachina>), kept in [`cem`] with its notices. Each
//! singer is a Kelly-Lochbaum waveguide vocal tract with a nasal branch, excited by a
//! glottal-flow model with per-singer pitch, timing and shape variation; consonants are short
//! recorded noise bursts filtered through the same tract. A "director" turns SAMPA syllables
//! into timed vowel and consonant transitions.
//!
//! This crate adds what PMS needs around it: a [`ChoirSynth`] that implements
//! [`PmsInstrument`] (so it can sit in the suite catalog, take MPE pitch, micro-tuning, wear and
//! the CC map), any host sample rate, deterministic seeding, lyrics that advance per note, and a
//! full-choir mode that splits held notes across soprano, alto, tenor and bass sections.
//!
//! License: GPL-3.0-or-later for this crate as a whole; the `cem` files stay LGPL-2.1-or-later.

pub mod cem;

use std::sync::mpsc;

use cem::director::{Director, Message};
use cem::resampler::Resampler;
pub use cem::VoicePart;
use pms_education::{ControlGroup, ControlSpec, PmsInstrument, Wear};

/// Which singers an instance holds.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ChoirKind {
    /// One section singing in unison, monophonic with legato.
    Section(PartSel, u8),
    /// Four sections; held notes are dealt out top-down to soprano, alto, tenor, bass.
    Satb(u8),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PartSel {
    Soprano,
    Alto,
    Tenor,
    Bass,
}

impl PartSel {
    fn part(self) -> VoicePart {
        match self {
            PartSel::Soprano => VoicePart::Soprano,
            PartSel::Alto => VoicePart::Alto,
            PartSel::Tenor => VoicePart::Tenor,
            PartSel::Bass => VoicePart::Bass,
        }
    }
    /// The note range the engine sings for each part (outside it the part is silent).
    pub fn range(self) -> (u8, u8) {
        match self {
            PartSel::Soprano => (57, 88),
            PartSel::Alto => (48, 79),
            PartSel::Tenor => (43, 72),
            PartSel::Bass => (36, 67),
        }
    }
}

const SATB: [PartSel; 4] = [PartSel::Soprano, PartSel::Alto, PartSel::Tenor, PartSel::Bass];

/// Ready-made vowels for the "Vowel" control, in SAMPA, when no lyrics are set.
pub const VOWELS: [&str; 8] = ["A", "E", "i", "o", "u", "O", "m", "n"];

pub static CONTROLS: [ControlSpec; 13] = [
    ControlSpec::new("dynamics", "Dynamics", ControlGroup::Performance, Some(11)),
    ControlSpec::new("vibrato", "Vibrato", ControlGroup::Performance, Some(1)),
    ControlSpec::new("intensity", "Intensity", ControlGroup::Excitation, Some(2)),
    ControlSpec::new("brightness", "Brightness", ControlGroup::Resonator, Some(74)),
    ControlSpec::new("consonants", "Consonant Volume", ControlGroup::Excitation, Some(71)),
    ControlSpec::new("attack", "Attack Rate", ControlGroup::Performance, Some(73)),
    ControlSpec::new("release", "Release Rate", ControlGroup::Performance, Some(72)),
    ControlSpec::new("width", "Stereo Width", ControlGroup::Space, Some(10)),
    ControlSpec::new("exciter", "Exciter", ControlGroup::Resonator, Some(75)),
    ControlSpec::new("spread", "Time Spread", ControlGroup::Mechanics, Some(76)),
    ControlSpec::new("vowel", "Vowel", ControlGroup::Resonator, Some(77)),
    ControlSpec::new("advance", "Advance Syllable", ControlGroup::Performance, Some(78)),
    ControlSpec::new("accent", "Accent", ControlGroup::Performance, Some(79)),
];

const DEFAULTS: [f64; 13] = [1.0, 0.4, 0.5, 1.0, 0.5, 0.75, 0.5, 0.7, 0.5, 0.5, 0.0, 1.0, 0.0];

/// One section: a director, the sender that feeds it, and resamplers for non-48 kHz hosts.
struct Section {
    director: Director,
    tx: mpsc::Sender<Message>,
    rs: Option<(Resampler, Resampler)>,
    /// The note this section is singing, if any.
    note: Option<u8>,
    /// Pitch offset applied through the engine's bend, in semitones.
    offset: f32,
}

impl Section {
    fn new(sel: PartSel, singers: u8, fs: f64) -> Self {
        let (tx, rx) = mpsc::channel();
        let director = Director::new(sel.part(), singers.clamp(1, 8) as usize, rx);
        let rs = if (fs - cem::SAMPLE_RATE as f64).abs() > 0.5 {
            Some((Resampler::new(fs as f32), Resampler::new(fs as f32)))
        } else {
            None
        };
        Self { director, tx, rs, note: None, offset: 0.0 }
    }

    fn send(&self, m: Message) {
        let _ = self.tx.send(m);
    }

    #[inline]
    fn next(&mut self) -> (f32, f32) {
        match &mut self.rs {
            None => self.director.generate(),
            Some((l, r)) => {
                while !l.has_output() {
                    let (a, b) = self.director.generate();
                    l.add_input(a);
                    r.add_input(b);
                }
                (l.get_output(), r.get_output())
            }
        }
    }
}

pub struct ChoirSynth {
    kind: ChoirKind,
    fs: f64,
    sections: Vec<Section>,
    held: Vec<u8>,
    controls: [f64; 13],
    lyrics: Vec<String>,
    syllable: usize,
    bend: f64,
    bend_range: f64,
    note_bend: [f64; 128],
    a4: f64,
    micro: [f64; 12],
    wear: Wear,
}

impl ChoirSynth {
    pub fn new(kind: ChoirKind, fs: f64, seed: u64) -> Self {
        cem::random::reseed((seed as u32) ^ ((seed >> 32) as u32) ^ 0x5EED_C401);
        let sections = match kind {
            ChoirKind::Section(p, n) => vec![Section::new(p, n, fs)],
            ChoirKind::Satb(n) => SATB.iter().map(|&p| Section::new(p, n, fs)).collect(),
        };
        let mut s = Self {
            kind,
            fs,
            sections,
            held: Vec::with_capacity(16),
            controls: DEFAULTS,
            lyrics: Vec::new(),
            syllable: 0,
            bend: 0.0,
            bend_range: 2.0,
            note_bend: [0.0; 128],
            a4: 440.0,
            micro: [0.0; 12],
            wear: Wear::default(),
        };
        for i in 0..CONTROLS.len() {
            s.push_control(i);
        }
        s
    }

    pub fn kind(&self) -> ChoirKind {
        self.kind
    }

    pub fn sample_rate(&self) -> f64 {
        self.fs
    }

    /// Words to sing, as space- or dot-separated SAMPA syllables ("A ve ma ri a").
    /// Each note-on takes the next syllable while "Advance Syllable" is on.
    pub fn set_lyrics(&mut self, text: &str) {
        self.lyrics = text.replace('.', " ").split_whitespace().map(str::to_string).collect();
        self.syllable = 0;
    }

    fn broadcast(&self, f: impl Fn() -> Message) {
        for s in &self.sections {
            s.send(f());
        }
    }

    fn push_control(&mut self, i: usize) {
        let v = self.controls[i] as f32;
        match CONTROLS[i].id {
            "dynamics" => self.broadcast(|| Message::SetVolume { volume: v }),
            "vibrato" => self.broadcast(|| Message::SetVibrato { vibrato: v }),
            "intensity" => self.broadcast(|| Message::SetIntensity { intensity: v }),
            "brightness" => self.broadcast(|| Message::SetBrightness { brightness: v }),
            "consonants" => self.broadcast(|| Message::SetConsonantVolume { volume: v }),
            "attack" => self.broadcast(|| Message::SetAttackRate { attack: v }),
            "release" => self.broadcast(|| Message::SetReleaseRate { release: v }),
            "width" => self.broadcast(|| Message::SetStereoWidth { width: v }),
            "exciter" => self.broadcast(|| Message::SetExciterStrength { strength: v * 0.9 }),
            "spread" => {
                // 0..100 ms of onset spread between singers, as in the original plugin.
                let max_delay = (v as f64 * 100.0 * cem::SAMPLE_RATE as f64 / 1000.0) as i64;
                self.broadcast(|| Message::SetMaxVoiceDelay { max_delay })
            }
            "accent" => self.broadcast(|| Message::SetAccent { accent: v >= 0.5 }),
            _ => {}
        }
    }

    fn current_syllable(&mut self, advance: bool) -> String {
        if self.lyrics.is_empty() {
            let i = (self.controls[10] * (VOWELS.len() - 1) as f64).round() as usize;
            return VOWELS[i.min(VOWELS.len() - 1)].to_string();
        }
        if advance {
            let s = self.lyrics[self.syllable % self.lyrics.len()].clone();
            self.syllable = (self.syllable + 1) % self.lyrics.len();
            s
        } else {
            self.lyrics[self.syllable % self.lyrics.len()].clone()
        }
    }

    /// Total pitch offset in semitones for `note`: bend, A4, micro-tuning, MPE bend.
    fn offset_for(&self, note: u8) -> f32 {
        let a4 = 12.0 * (self.a4 / 440.0).log2();
        let micro = self.micro[(note % 12) as usize] / 100.0;
        (self.bend * self.bend_range + a4 + micro + self.note_bend[note as usize]) as f32
    }

    fn sing(&mut self, sec: usize, note: u8, velocity: f32, syllable: String, legato: bool) {
        let offset = self.offset_for(note);
        let s = &mut self.sections[sec];
        if (offset - s.offset).abs() > 1e-4 {
            s.offset = offset;
            s.send(Message::SetPitchBend { semitones: offset });
        }
        s.send(Message::NoteOn {
            syllable,
            note_index: note as i32,
            velocity,
            continue_syllable: legato,
        });
        s.note = Some(note);
    }

    fn silence(&mut self, sec: usize) {
        let s = &mut self.sections[sec];
        if s.note.take().is_some() {
            s.send(Message::NoteOff);
        }
    }

    /// Deals the held notes out to sections. Each section keeps its note if it still has one.
    fn revoice(&mut self, velocity: f32, fresh: Option<u8>) {
        let advance = self.controls[11] >= 0.5;
        match self.kind {
            ChoirKind::Section(..) => {
                // Monophonic, last-note priority, legato back to the previous held note.
                match self.held.last().copied() {
                    Some(n) => {
                        let legato = self.sections[0].note.is_some();
                        let new_syllable = fresh == Some(n) && advance;
                        let syl = self.current_syllable(new_syllable);
                        self.sing(0, n, velocity, syl, legato && !new_syllable);
                    }
                    None => self.silence(0),
                }
            }
            ChoirKind::Satb(_) => {
                let mut notes = self.held.clone();
                notes.sort_unstable_by(|a, b| b.cmp(a));
                notes.dedup();
                let mut want: [Option<u8>; 4] = [None; 4];
                // Top-down: each note goes to the highest free part that can sing it and that
                // sits below the part the previous (higher) note took.
                let mut floor = 0usize;
                for &n in notes.iter() {
                    if let Some(p) = (floor..4).find(|&p| {
                        let (lo, hi) = SATB[p].range();
                        want[p].is_none() && n >= lo && n <= hi
                    }) {
                        want[p] = Some(n);
                        floor = p + 1;
                    }
                }
                let syl = if fresh.is_some() { Some(self.current_syllable(advance)) } else { None };
                for p in 0..4 {
                    match want[p] {
                        Some(n) if self.sections[p].note != Some(n) => {
                            let legato = self.sections[p].note.is_some();
                            let s = syl.clone().unwrap_or_else(|| self.current_syllable(false));
                            self.sing(p, n, velocity, s, legato && fresh.is_none());
                        }
                        Some(_) => {}
                        None => self.silence(p),
                    }
                }
            }
        }
    }
}

impl PmsInstrument for ChoirSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            return self.note_off(note);
        }
        self.held.retain(|&n| n != note);
        self.held.push(note);
        self.revoice(velocity as f32 / 127.0, Some(note));
    }

    fn note_off(&mut self, note: u8) {
        let before = self.held.len();
        self.held.retain(|&n| n != note);
        if self.held.len() != before {
            self.revoice(0.8, None);
        }
        self.note_bend[note as usize] = 0.0;
    }

    fn control_change(&mut self, cc: u8, value: u8) {
        if cc == 123 || cc == 120 {
            return self.panic();
        }
        if let Some(i) = CONTROLS.iter().position(|c| c.cc == Some(cc)) {
            self.controls[i] = value as f64 / 127.0;
            self.push_control(i);
        }
    }

    fn pitch_bend(&mut self, value_14bit: u16) {
        self.bend = (value_14bit as f64 - 8192.0) / 8192.0;
        for i in 0..self.sections.len() {
            if let Some(n) = self.sections[i].note {
                let off = self.offset_for(n);
                self.sections[i].offset = off;
                self.sections[i].send(Message::SetPitchBend { semitones: off });
            }
        }
    }

    fn set_bend_range(&mut self, semitones: f64) {
        self.bend_range = semitones;
    }

    fn channel_pressure(&mut self, v: f64) {
        // Pressure leans on the breath: intensity follows it.
        self.controls[2] = v.clamp(0.0, 1.0);
        self.push_control(2);
    }

    fn note_bend(&mut self, note: u8, semitones: f64) {
        self.note_bend[note as usize] = semitones;
        for i in 0..self.sections.len() {
            if self.sections[i].note == Some(note) {
                let off = self.offset_for(note);
                self.sections[i].offset = off;
                self.sections[i].send(Message::SetPitchBend { semitones: off });
            }
        }
    }

    fn note_timbre(&mut self, _note: u8, v: f64) {
        self.controls[3] = v.clamp(0.0, 1.0);
        self.push_control(3);
    }

    fn controls(&self) -> &'static [ControlSpec] {
        &CONTROLS
    }

    fn set_control(&mut self, id: &str, norm: f64) -> bool {
        match CONTROLS.iter().position(|c| c.id == id) {
            Some(i) => {
                self.controls[i] = norm.clamp(0.0, 1.0);
                self.push_control(i);
                true
            }
            None => false,
        }
    }

    fn get_control(&self, id: &str) -> Option<f64> {
        CONTROLS.iter().position(|c| c.id == id).map(|i| self.controls[i])
    }

    fn set_wear(&mut self, wear: Wear) {
        // A tired choir: singers drift further from each other.
        let r = (0.1 + 0.6 * wear.amount.clamp(0.0, 1.0)) as f32;
        self.broadcast(|| Message::SetRandomize { randomize: r });
        self.wear = wear;
    }

    fn wear(&self) -> Wear {
        self.wear
    }

    fn set_tuning_hz(&mut self, a4: f64) {
        self.a4 = a4.clamp(380.0, 480.0);
    }

    fn set_micro_tuning(&mut self, cents: [f64; 12]) {
        self.micro = cents;
    }

    fn panic(&mut self) {
        self.held.clear();
        for i in 0..self.sections.len() {
            self.silence(i);
        }
    }

    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let n = out_l.len().min(out_r.len());
        out_l[..n].fill(0.0);
        out_r[..n].fill(0.0);
        for s in &mut self.sections {
            for i in 0..n {
                let (l, r) = s.next();
                out_l[i] += l;
                out_r[i] += r;
            }
        }
    }
}
