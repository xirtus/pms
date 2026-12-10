//! The whole suite as one instrument: catalog, program changes and the MIDI layer
//! that every engine shares.
//!
//! MIDI layer, in order:
//!   - `learn` remaps (any CC -> any control id of the loaded instrument)
//!   - universal CCs (below), identical on every instrument
//!   - NRPN: MSB 0 = control table index; MSB 1 = universal slot (14-bit values)
//!   - RPN 0/1/2 bend range, fine and coarse tuning
//!   - everything else goes to the engine's own CC map
//!   - MPE (lower zone): per-channel bend, pressure and timbre
//!
//! | CC  | Universal control          | CC  | Universal control               |
//! |-----|----------------------------|-----|---------------------------------|
//! | 102 | Wear (master)              | 108 | Which individual (wear seed)    |
//! | 103 | Wear: tuning trim          | 109 | Velocity curve (64 = linear)    |
//! | 104 | Wear: exciter trim         | 110 | A4 tuning 392..466 Hz           |
//! | 105 | Wear: loss trim            | 111 | Temperament preset              |
//! | 106 | Wear: noise trim           | 112 | Aftertouch target               |
//! | 107 | Wear: structure trim       |     |                                 |

use crate::bass::{BassKind, BassSynth};
use crate::bowed_string::{InstrumentKind, MicroTuningPreset};
use crate::drums::{DrumKitPreset, DrumKitSynth};
use crate::flute::{FluteKind, FluteSynth};
use crate::instrument::PmsInstrument;
use crate::midi::StringsSynth;
use crate::piano::{PianoKind, PianoSynth};
use crate::plucked::{PluckedKind, PluckedSynth};
use crate::reed::{ReedKind, ReedSynth};
use crate::trumpet::{BrassKind, TrumpetSynth};
use crate::wear::{Wear, WEAR_DOMAINS};

#[derive(Clone, Copy, Debug)]
enum Make {
    Strings(InstrumentKind, bool),
    Brass(BrassKind),
    Reed(ReedKind),
    Flute(FluteKind),
    Bass(BassKind),
    Plucked(PluckedKind),
    Piano(PianoKind),
    Drums(DrumKitPreset),
}

#[derive(Clone, Copy, Debug)]
pub struct InstrumentDef {
    pub id: &'static str,
    pub name: &'static str,
    pub family: &'static str,
    /// Sounding MIDI range.
    pub range: (u8, u8),
    make: Make,
}

const fn d(id: &'static str, name: &'static str, family: &'static str, lo: u8, hi: u8, make: Make) -> InstrumentDef {
    InstrumentDef { id, name, family, range: (lo, hi), make }
}

/// Catalog order is the MIDI program number, so only ever append.
pub static CATALOG: &[InstrumentDef] = &[
    d("solo_violin", "Solo Violin", "strings", 55, 103, Make::Strings(InstrumentKind::Violin, false)),
    d("solo_viola", "Solo Viola", "strings", 48, 91, Make::Strings(InstrumentKind::Viola, false)),
    d("solo_cello", "Solo Cello", "strings", 36, 84, Make::Strings(InstrumentKind::Cello, false)),
    d("solo_bass", "Solo Double Bass", "strings", 28, 67, Make::Strings(InstrumentKind::Bass, false)),
    d("sec_violin", "Violin Section", "strings", 55, 103, Make::Strings(InstrumentKind::Violin, true)),
    d("sec_viola", "Viola Section", "strings", 48, 91, Make::Strings(InstrumentKind::Viola, true)),
    d("sec_cello", "Cello Section", "strings", 36, 84, Make::Strings(InstrumentKind::Cello, true)),
    d("sec_bass", "Bass Section", "strings", 28, 67, Make::Strings(InstrumentKind::Bass, true)),
    d("bb_trumpet", "Bb Trumpet", "brass", 52, 86, Make::Brass(BrassKind::BbTrumpet)),
    d("c_trumpet", "C Trumpet", "brass", 54, 88, Make::Brass(BrassKind::CTrumpet)),
    d("piccolo_trumpet", "Piccolo Trumpet", "brass", 62, 93, Make::Brass(BrassKind::PiccoloTrumpet)),
    d("bb_flugelhorn", "Bb Flugelhorn", "brass", 52, 84, Make::Brass(BrassKind::BbFlugelhorn)),
    d("eb_flugelhorn", "Eb Flugelhorn", "brass", 55, 89, Make::Brass(BrassKind::EbFlugelhorn)),
    d("alto_trombone", "Alto Trombone", "brass", 45, 77, Make::Brass(BrassKind::AltoTrombone)),
    d("tenor_trombone", "Tenor Trombone", "brass", 34, 74, Make::Brass(BrassKind::TenorTrombone)),
    d("tenor_bass_trombone", "Tenor-Bass Trombone", "brass", 34, 72, Make::Brass(BrassKind::TenorBassTrombone)),
    d("bass_trombone", "Bass Trombone", "brass", 29, 70, Make::Brass(BrassKind::BassTrombone)),
    d("double_bass_trombone", "Contrabass Trombone", "brass", 24, 65, Make::Brass(BrassKind::DoubleBassTrombone)),
    d("french_horn_f", "French Horn in F", "brass", 35, 77, Make::Brass(BrassKind::FrenchHornF)),
    d("french_horn_bb", "French Horn in Bb", "brass", 35, 81, Make::Brass(BrassKind::FrenchHornBb)),
    d("euphonium", "Euphonium", "brass", 34, 74, Make::Brass(BrassKind::Euphonium)),
    d("bass_tuba", "Tuba in Eb", "brass", 24, 65, Make::Brass(BrassKind::BassTuba)),
    d("contrabass_tuba", "Bass Tuba", "brass", 22, 60, Make::Brass(BrassKind::ContrabassTuba)),
    d("bb_clarinet", "Bb Clarinet", "reeds", 50, 94, Make::Reed(ReedKind::BbClarinet)),
    d("eb_clarinet", "Eb Clarinet", "reeds", 55, 99, Make::Reed(ReedKind::EbClarinet)),
    d("bass_clarinet", "Bass Clarinet", "reeds", 34, 79, Make::Reed(ReedKind::BassClarinet)),
    d("soprano_sax", "Soprano Sax", "reeds", 56, 88, Make::Reed(ReedKind::SopranoSax)),
    d("alto_sax", "Alto Sax", "reeds", 49, 83, Make::Reed(ReedKind::AltoSax)),
    d("tenor_sax", "Tenor Sax", "reeds", 44, 78, Make::Reed(ReedKind::TenorSax)),
    d("baritone_sax", "Baritone Sax", "reeds", 36, 71, Make::Reed(ReedKind::BaritoneSax)),
    d("oboe", "Oboe", "reeds", 58, 91, Make::Reed(ReedKind::Oboe)),
    d("english_horn", "English Horn", "reeds", 52, 84, Make::Reed(ReedKind::EnglishHorn)),
    d("bassoon", "Bassoon", "reeds", 34, 76, Make::Reed(ReedKind::Bassoon)),
    d("contrabassoon", "Contrabassoon", "reeds", 22, 58, Make::Reed(ReedKind::Contrabassoon)),
    d("flute", "Concert Flute", "flutes", 59, 98, Make::Flute(FluteKind::Concert)),
    d("piccolo", "Piccolo", "flutes", 74, 108, Make::Flute(FluteKind::Piccolo)),
    d("alto_flute", "Alto Flute", "flutes", 55, 91, Make::Flute(FluteKind::Alto)),
    d("bass_flute", "Bass Flute", "flutes", 48, 84, Make::Flute(FluteKind::Bass)),
    d("variflute", "VariFlute", "flutes", 55, 98, Make::Flute(FluteKind::VariFlute)),
    d("p_bass", "P-Bass", "basses", 28, 67, Make::Bass(BassKind::PBass)),
    d("j_bass", "J-Bass", "basses", 28, 67, Make::Bass(BassKind::JBass)),
    d("musicman", "MM Bass", "basses", 28, 67, Make::Bass(BassKind::MusicMan)),
    d("fretless", "Fretless Bass", "basses", 28, 67, Make::Bass(BassKind::Fretless)),
    d("upright", "Upright Bass", "basses", 28, 67, Make::Bass(BassKind::Upright)),
    d("violin_bass", "Violin Bass", "basses", 28, 67, Make::Bass(BassKind::ViolinBass)),
    d("imperial6", "6-String Bass", "basses", 23, 72, Make::Bass(BassKind::Imperial6)),
    d("concert_harp", "Concert Harp", "plucked", 23, 103, Make::Plucked(PluckedKind::ConcertHarp)),
    d("celtic_harp", "Celtic Harp", "plucked", 36, 93, Make::Plucked(PluckedKind::CelticHarp)),
    d("classical_guitar", "Classical Guitar", "plucked", 40, 83, Make::Plucked(PluckedKind::ClassicalGuitar)),
    d("guitar_arpeggios", "Fingerpicked Guitar", "plucked", 40, 83, Make::Plucked(PluckedKind::GuitarArpeggios)),
    d("concert_grand", "Concert Grand", "pianos", 21, 108, Make::Piano(PianoKind::ConcertGrand)),
    d("felt_upright", "Felt Upright", "pianos", 21, 108, Make::Piano(PianoKind::FeltUpright)),
    d("honky_tonk", "Honky-Tonk", "pianos", 21, 108, Make::Piano(PianoKind::HonkyTonk)),
    d("fortepiano", "Fortepiano", "pianos", 29, 89, Make::Piano(PianoKind::Fortepiano)),
    d("rhodes", "Tine Electric Piano", "pianos", 28, 100, Make::Piano(PianoKind::Rhodes)),
    d("wurlitzer", "Reed Electric Piano", "pianos", 33, 96, Make::Piano(PianoKind::Wurlitzer)),
    d("studio_kit", "Studio Maple Kit", "drums", 35, 59, Make::Drums(DrumKitPreset::StudioMaple)),
    d("rock_kit", "Rock Birch Kit", "drums", 35, 59, Make::Drums(DrumKitPreset::RockBirch)),
    d("metal_kit", "Metal Kit", "drums", 35, 59, Make::Drums(DrumKitPreset::MetalPunch)),
    d("jazz_kit", "Jazz Bop Kit", "drums", 35, 59, Make::Drums(DrumKitPreset::JazzBop)),
    d("extreme_kit", "Extreme Kit", "drums", 35, 59, Make::Drums(DrumKitPreset::ExtremeBlast)),
];

impl InstrumentDef {
    pub fn find(id: &str) -> Option<&'static InstrumentDef> {
        CATALOG.iter().find(|x| x.id == id)
    }

    pub fn build(&self, fs: f64, seed: u64) -> Box<dyn PmsInstrument> {
        match self.make {
            Make::Strings(k, section) => {
                let n = if section { k.default_section_players() } else { 1 };
                Box::new(StringsSynth::new(k, fs, n, seed))
            }
            Make::Brass(k) => Box::new(TrumpetSynth::new(k, fs, seed)),
            Make::Reed(k) => Box::new(ReedSynth::new(k, fs, seed)),
            Make::Flute(k) => Box::new(FluteSynth::with_kind(k, fs, seed)),
            Make::Bass(k) => Box::new(BassSynth::new(k, fs, seed)),
            Make::Plucked(k) => Box::new(PluckedSynth::new(fs, k, seed)),
            Make::Piano(k) => Box::new(PianoSynth::new(k, fs, 32, seed)),
            Make::Drums(k) => Box::new(DrumKitSynth::new(k, fs, seed)),
        }
    }
}

pub const CC_WEAR: u8 = 102;
pub const CC_WEAR_TRIM0: u8 = 103;
pub const CC_WEAR_SEED: u8 = 108;
pub const CC_VELOCITY_CURVE: u8 = 109;
pub const CC_TUNING_A4: u8 = 110;
pub const CC_TEMPERAMENT: u8 = 111;
pub const CC_PRESSURE_TARGET: u8 = 112;

const TEMPERAMENTS: [MicroTuningPreset; 6] = [
    MicroTuningPreset::Equal,
    MicroTuningPreset::JustMajor,
    MicroTuningPreset::Pythagorean,
    MicroTuningPreset::MaqamRast,
    MicroTuningPreset::MaqamBayati,
    MicroTuningPreset::MaqamHijaz,
];

#[derive(Clone, Copy, PartialEq)]
enum ParamSel {
    None,
    Rpn(u16),
    Nrpn(u16),
}

pub struct Suite {
    fs: f64,
    seed: u64,
    def: &'static InstrumentDef,
    engine: Box<dyn PmsInstrument>,
    wear: Wear,
    a4: f64,
    fine_cents: f64,
    coarse_st: i32,
    temperament: usize,
    vel_gamma: f64,
    /// None = the engine's native aftertouch response.
    pressure_target: Option<usize>,
    learn: [Option<&'static str>; 128],
    sel: ParamSel,
    data_msb: u8,
    mpe_members: u8,
    mpe_note: [Option<u8>; 16],
    mpe_bend: [f64; 16],
    mpe_bend_range: f64,
    bend_range: f64,
}

impl Suite {
    pub fn new(id: &str, fs: f64, seed: u64) -> Option<Self> {
        let def = InstrumentDef::find(id)?;
        Some(Self {
            fs,
            seed,
            def,
            engine: def.build(fs, seed),
            wear: Wear::default(),
            a4: 440.0,
            fine_cents: 0.0,
            coarse_st: 0,
            temperament: 0,
            vel_gamma: 1.0,
            pressure_target: None,
            learn: [None; 128],
            sel: ParamSel::None,
            data_msb: 0,
            mpe_members: 0,
            mpe_note: [None; 16],
            mpe_bend: [0.0; 16],
            mpe_bend_range: 48.0,
            bend_range: 2.0,
        })
    }

    pub fn def(&self) -> &'static InstrumentDef {
        self.def
    }
    pub fn engine(&self) -> &dyn PmsInstrument {
        self.engine.as_ref()
    }
    pub fn engine_mut(&mut self) -> &mut dyn PmsInstrument {
        self.engine.as_mut()
    }
    pub fn wear(&self) -> Wear {
        self.wear
    }

    /// Swap the loaded instrument, keeping wear, tuning and velocity settings.
    pub fn load(&mut self, def: &'static InstrumentDef) {
        self.def = def;
        self.engine = def.build(self.fs, self.seed);
        self.learn = [None; 128];
        self.pressure_target = None;
        self.mpe_note = [None; 16];
        self.engine.set_bend_range(self.bend_range);
        if !self.wear.is_mint() {
            self.engine.set_wear(self.wear);
        }
        self.apply_tuning();
        if self.temperament != 0 {
            self.engine.set_micro_tuning(TEMPERAMENTS[self.temperament].cents());
        }
    }

    pub fn set_wear(&mut self, w: Wear) {
        self.wear = w;
        self.engine.set_wear(w);
    }

    /// Route a CC to a control of the current instrument. False if the id is unknown.
    pub fn learn(&mut self, cc: u8, id: &str) -> bool {
        match self.engine.controls().iter().find(|c| c.id == id) {
            Some(c) => {
                self.learn[(cc & 127) as usize] = Some(c.id);
                true
            }
            None => false,
        }
    }

    /// Enable an MPE lower zone with `members` channels (0 = off).
    pub fn set_mpe(&mut self, members: u8) {
        self.mpe_members = members.min(15);
        self.mpe_note = [None; 16];
        self.mpe_bend = [0.0; 16];
    }

    fn apply_tuning(&mut self) {
        let hz = self.a4 * 2f64.powf(self.fine_cents / 1200.0);
        // Engines with a historical default pitch keep it until tuning is touched.
        if (hz - 440.0).abs() > 1e-9 {
            self.engine.set_tuning_hz(hz);
        }
    }

    fn shape_velocity(&self, v: u8) -> u8 {
        if v == 0 || self.vel_gamma == 1.0 {
            return v;
        }
        ((v as f64 / 127.0).powf(self.vel_gamma) * 127.0).round().clamp(1.0, 127.0) as u8
    }

    fn transpose(&self, note: u8) -> u8 {
        (note as i32 + self.coarse_st).clamp(0, 127) as u8
    }

    /// Feed one complete channel message (status byte included).
    pub fn midi(&mut self, msg: &[u8]) {
        let Some(&st) = msg.first() else { return };
        let (d1, d2) = (
            msg.get(1).copied().unwrap_or(0) & 127,
            msg.get(2).copied().unwrap_or(0) & 127,
        );
        let ch = (st & 15) as usize;
        let mpe = self.mpe_members > 0 && (1..=self.mpe_members as usize).contains(&ch);
        match st & 0xF0 {
            0x90 if d2 > 0 => {
                let n = self.transpose(d1);
                if mpe {
                    self.mpe_note[ch] = Some(n);
                    self.engine.note_bend(n, self.mpe_bend[ch]);
                }
                let v = self.shape_velocity(d2);
                self.engine.note_on(n, v);
            }
            0x80 | 0x90 => {
                let n = self.transpose(d1);
                if mpe && self.mpe_note[ch] == Some(n) {
                    self.mpe_note[ch] = None;
                }
                let rel = if st & 0xF0 == 0x80 { d2 } else { 64 };
                self.engine.note_off_velocity(n, rel);
            }
            0xA0 => {
                let n = self.transpose(d1);
                self.engine.poly_pressure(n, d2 as f64 / 127.0);
            }
            0xB0 => match (mpe, d1, self.mpe_note[ch]) {
                (true, 74, Some(n)) => self.engine.note_timbre(n, d2 as f64 / 127.0),
                _ => self.cc(d1, d2),
            },
            0xC0 => {
                if let Some(def) = CATALOG.get(d1 as usize) {
                    self.load(def);
                }
            }
            0xD0 => {
                let v = d1 as f64 / 127.0;
                match (mpe, self.mpe_note[ch]) {
                    (true, Some(n)) => self.engine.poly_pressure(n, v),
                    (true, None) => {}
                    _ => match self.pressure_target {
                        Some(i) => {
                            let id = self.engine.controls()[i].id;
                            self.engine.set_control(id, v);
                        }
                        None => self.engine.channel_pressure(v),
                    },
                }
            }
            0xE0 => {
                let v14 = (d2 as u16) << 7 | d1 as u16;
                if mpe {
                    let st = (v14 as f64 - 8192.0) / 8192.0 * self.mpe_bend_range;
                    self.mpe_bend[ch] = st;
                    if let Some(n) = self.mpe_note[ch] {
                        self.engine.note_bend(n, st);
                    }
                } else {
                    self.engine.pitch_bend(v14);
                }
            }
            _ => {}
        }
    }

    fn universal(&mut self, cc: u8, v: f64) -> bool {
        match cc {
            CC_WEAR => {
                let mut w = self.wear;
                w.amount = v;
                self.set_wear(w);
            }
            c if (CC_WEAR_TRIM0..CC_WEAR_TRIM0 + WEAR_DOMAINS as u8).contains(&c) => {
                let mut w = self.wear;
                w.trim[(c - CC_WEAR_TRIM0) as usize] = 2.0 * v;
                self.set_wear(w);
            }
            CC_WEAR_SEED => {
                let mut w = self.wear;
                w.seed = 1 + (v * 127.0).round() as u64;
                self.set_wear(w);
            }
            CC_VELOCITY_CURVE => self.vel_gamma = 2f64.powf((64.0 - v * 127.0) / 40.0),
            CC_TUNING_A4 => {
                self.a4 = 392.0 + 74.0 * v;
                let hz = self.a4 * 2f64.powf(self.fine_cents / 1200.0);
                self.engine.set_tuning_hz(hz);
            }
            CC_TEMPERAMENT => {
                self.temperament =
                    ((v * 127.0) as usize * TEMPERAMENTS.len() / 128).min(TEMPERAMENTS.len() - 1);
                self.engine.set_micro_tuning(TEMPERAMENTS[self.temperament].cents());
            }
            CC_PRESSURE_TARGET => {
                let i = (v * 127.0).round() as usize;
                self.pressure_target = (i > 0 && i <= self.engine.controls().len()).then(|| i - 1);
            }
            _ => return false,
        }
        true
    }

    fn data_entry(&mut self, value14: u16) {
        let v = value14 as f64 / 16383.0;
        match self.sel {
            ParamSel::Rpn(0) => {
                self.bend_range = (value14 >> 7) as f64 + (value14 & 127) as f64 / 100.0;
                self.engine.set_bend_range(self.bend_range);
            }
            ParamSel::Rpn(1) => {
                self.fine_cents = (value14 as f64 - 8192.0) / 8192.0 * 100.0;
                let hz = self.a4 * 2f64.powf(self.fine_cents / 1200.0);
                self.engine.set_tuning_hz(hz);
            }
            ParamSel::Rpn(2) => {
                self.engine.panic();
                self.coarse_st = (value14 >> 7) as i32 - 64;
            }
            ParamSel::Rpn(6) => self.set_mpe((value14 >> 7) as u8),
            ParamSel::Nrpn(n) if n < 128 => {
                if let Some(c) = self.engine.controls().get(n as usize) {
                    self.engine.set_control(c.id, v);
                }
            }
            ParamSel::Nrpn(n) if n >> 7 == 1 => {
                self.universal(CC_WEAR + (n & 127) as u8, v);
            }
            _ => {}
        }
    }

    pub fn cc(&mut self, cc: u8, value: u8) {
        let v = value as f64 / 127.0;
        if let Some(id) = self.learn[(cc & 127) as usize] {
            self.engine.set_control(id, v);
            return;
        }
        match cc {
            99 => self.sel = ParamSel::Nrpn((value as u16) << 7 | 127),
            98 => {
                let msb = match self.sel {
                    ParamSel::Nrpn(n) => n & 0x3F80,
                    _ => 0,
                };
                self.sel = ParamSel::Nrpn(msb | value as u16);
            }
            101 => self.sel = ParamSel::Rpn((value as u16) << 7 | 127),
            100 => {
                let msb = match self.sel {
                    ParamSel::Rpn(n) => n & 0x3F80,
                    _ => 0,
                };
                self.sel = ParamSel::Rpn(msb | value as u16);
            }
            6 if self.sel != ParamSel::None => {
                self.data_msb = value;
                self.data_entry((value as u16) << 7);
            }
            38 if self.sel != ParamSel::None => {
                self.data_entry((self.data_msb as u16) << 7 | value as u16);
            }
            CC_WEAR..=CC_PRESSURE_TARGET => {
                self.universal(cc, v);
            }
            _ => self.engine.control_change(cc, value),
        }
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        self.midi(&[0x90, note, velocity]);
    }
    pub fn note_off(&mut self, note: u8) {
        self.midi(&[0x80, note, 64]);
    }
    pub fn pitch_bend(&mut self, v14: u16) {
        self.midi(&[0xE0, (v14 & 127) as u8, (v14 >> 7) as u8]);
    }
    pub fn panic(&mut self) {
        self.engine.panic();
        self.mpe_note = [None; 16];
    }
    pub fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        self.engine.render(out_l, out_r);
    }
}
