//! PMS Physical Modeling Suite as a CLAP + VST3 instrument, built on NIH-plug.
//!
//! This replaces the hand-rolled C-ABI shell in `pms-clap` with one codebase that exports
//! both CLAP and VST3, gets sample-accurate automation and typed parameters, and checks the
//! audio thread for allocations in debug builds. The DSP is untouched: every event is turned
//! back into the raw MIDI the [`Suite`] already understands, so MPE, RPN/NRPN, MIDI learn and
//! the universal CCs behave exactly as in the standalone engine.
//!
//! Credits: NIH-plug by Robbert van der Helm (ISC), <https://github.com/robbert-vdh/nih-plug>.

use std::num::NonZeroU32;
use std::sync::Arc;

use nih_plug::prelude::*;
use pms_choir::{ChoirKind, ChoirSynth, PartSel};
use pms_education::suite::{
    Suite, CATALOG, CC_TEMPERAMENT, CC_TUNING_A4, CC_VELOCITY_CURVE, CC_WEAR, CC_WEAR_SEED,
    CC_WEAR_TRIM0,
};

struct ExtraInstrument {
    id: &'static str,
    name: &'static str,
    kind: ChoirKind,
}

const EXTRA_INSTRUMENTS: &[ExtraInstrument] = &[
    ExtraInstrument {
        id: "choir_section",
        name: "Choir Section",
        kind: ChoirKind::Section(PartSel::Soprano, 4),
    },
    ExtraInstrument {
        id: "satb_choir",
        name: "SATB Choir",
        kind: ChoirKind::Satb(4),
    },
];

fn max_program() -> i32 {
    (CATALOG.len() + EXTRA_INSTRUMENTS.len()) as i32 - 1
}

fn program_name(index: usize) -> Option<&'static str> {
    if let Some(def) = CATALOG.get(index) {
        Some(def.name)
    } else {
        EXTRA_INSTRUMENTS.get(index - CATALOG.len()).map(|e| e.name)
    }
}

fn find_program(s: &str) -> Option<i32> {
    let s = s.trim().to_ascii_lowercase();
    if let Some(i) = CATALOG
        .iter()
        .position(|d| d.name.to_ascii_lowercase() == s || d.id == s)
    {
        return Some(i as i32);
    }
    if let Some(i) = EXTRA_INSTRUMENTS
        .iter()
        .position(|e| e.name.to_ascii_lowercase() == s || e.id == s)
    {
        return Some((CATALOG.len() + i) as i32);
    }
    s.parse().ok()
}

const TEMPERAMENTS: [&str; 6] = [
    "Equal",
    "Just Major",
    "Pythagorean",
    "Maqam Rast",
    "Maqam Bayati",
    "Maqam Hijaz",
];
const WEAR_DOMAINS: [&str; 5] = ["Tuning", "Exciter", "Loss", "Noise", "Structure"];
const SEED: u64 = 2026;

#[derive(Params)]
pub struct PmsParams {
    #[id = "program"]
    pub program: IntParam,
    #[id = "expr"]
    pub expression: FloatParam,
    #[id = "modwheel"]
    pub mod_wheel: FloatParam,
    #[id = "room"]
    pub room: FloatParam,
    #[id = "wear"]
    pub wear: FloatParam,
    #[id = "wear_tune"]
    pub wear_tuning: FloatParam,
    #[id = "wear_exc"]
    pub wear_exciter: FloatParam,
    #[id = "wear_loss"]
    pub wear_loss: FloatParam,
    #[id = "wear_noise"]
    pub wear_noise: FloatParam,
    #[id = "wear_struct"]
    pub wear_structure: FloatParam,
    #[id = "wear_seed"]
    pub wear_seed: IntParam,
    #[id = "a4"]
    pub tuning_a4: FloatParam,
    #[id = "temper"]
    pub temperament: IntParam,
    #[id = "velcurve"]
    pub velocity_curve: FloatParam,
    #[id = "mpe"]
    pub mpe_members: IntParam,
    #[id = "gain"]
    pub output_gain: FloatParam,
}

fn unit(name: &str, default: f32) -> FloatParam {
    FloatParam::new(name, default, FloatRange::Linear { min: 0.0, max: 1.0 })
        .with_unit(" %")
        .with_value_to_string(formatters::v2s_f32_percentage(0))
        .with_string_to_value(formatters::s2v_f32_percentage())
}

impl Default for PmsParams {
    fn default() -> Self {
        let wear_trim = |i: usize| unit(&format!("Wear {}", WEAR_DOMAINS[i]), 0.5);
        Self {
            program: IntParam::new(
                "Instrument",
                0,
                IntRange::Linear { min: 0, max: max_program() },
            )
            .with_value_to_string(Arc::new(|v| {
                program_name(v.max(0) as usize)
                    .map(str::to_string)
                    .unwrap_or_default()
            }))
            .with_string_to_value(Arc::new(find_program)),
            expression: unit("Expression", 1.0),
            mod_wheel: unit("Mod Wheel", 0.0),
            room: unit("Room", 0.25),
            wear: unit("Wear", 0.0),
            wear_tuning: wear_trim(0),
            wear_exciter: wear_trim(1),
            wear_loss: wear_trim(2),
            wear_noise: wear_trim(3),
            wear_structure: wear_trim(4),
            wear_seed: IntParam::new("Wear Seed", 0, IntRange::Linear { min: 0, max: 127 }),
            tuning_a4: FloatParam::new(
                "A4 Tuning",
                440.0,
                FloatRange::Linear { min: 392.0, max: 466.0 },
            )
            .with_step_size(0.1)
            .with_unit(" Hz"),
            temperament: IntParam::new("Temperament", 0, IntRange::Linear { min: 0, max: 5 })
                .with_value_to_string(Arc::new(|v| {
                    TEMPERAMENTS[v.clamp(0, 5) as usize].to_string()
                })),
            velocity_curve: unit("Velocity Curve", 0.5),
            mpe_members: IntParam::new("MPE Members", 0, IntRange::Linear { min: 0, max: 15 })
                .with_value_to_string(Arc::new(|v| {
                    if v == 0 { "Off".into() } else { format!("{v} ch") }
                })),
            output_gain: FloatParam::new(
                "Output",
                util::db_to_gain(0.0),
                FloatRange::Skewed {
                    min: util::db_to_gain(-36.0),
                    max: util::db_to_gain(12.0),
                    factor: FloatRange::gain_skew_factor(-36.0, 12.0),
                },
            )
            .with_smoother(SmoothingStyle::Logarithmic(30.0))
            .with_unit(" dB")
            .with_value_to_string(formatters::v2s_f32_gain_to_db(1))
            .with_string_to_value(formatters::s2v_f32_gain_to_db()),
        }
    }
}

/// Last value pushed into the engine, so parameters only become MIDI when they move.
#[derive(Default, Clone, Copy, PartialEq)]
struct Applied {
    program: i32,
    expr: u8,
    modw: u8,
    room: u8,
    wear: u8,
    trims: [u8; 5],
    seed: u8,
    a4_bits: u32,
    temper: u8,
    vel: u8,
    mpe: u8,
}

pub struct Pms {
    params: Arc<PmsParams>,
    suite: Option<Suite>,
    applied: Applied,
    sample_rate: f32,
}

impl Default for Pms {
    fn default() -> Self {
        Self {
            params: Arc::new(PmsParams::default()),
            suite: None,
            applied: Applied { program: -1, ..Default::default() },
            sample_rate: 48_000.0,
        }
    }
}

fn cc7(v: f32) -> u8 {
    (v.clamp(0.0, 1.0) * 127.0).round() as u8
}

impl Pms {
    fn build_suite_for_program(prog: usize, fs: f64) -> Option<Suite> {
        if let Some(def) = CATALOG.get(prog) {
            Suite::new(def.id, fs, SEED)
        } else if let Some(extra) = EXTRA_INSTRUMENTS.get(prog - CATALOG.len()) {
            let mut suite = Suite::new(CATALOG[0].id, fs, SEED)?;
            suite.load_external(Box::new(ChoirSynth::new(extra.kind, fs, SEED)));
            Some(suite)
        } else {
            None
        }
    }

    fn load_program_into(suite: &mut Suite, prog: usize, fs: f64) {
        if let Some(def) = CATALOG.get(prog) {
            suite.load(def);
        } else if let Some(extra) = EXTRA_INSTRUMENTS.get(prog - CATALOG.len()) {
            suite.load_external(Box::new(ChoirSynth::new(extra.kind, fs, SEED)));
        }
    }

    /// Pushes changed parameters into the suite. Program changes rebuild the engine, which
    /// allocates; that matches the old CLAP shell and is allowed explicitly.
    fn sync_params(&mut self, force: bool) {
        let p = &self.params;
        let Some(suite) = self.suite.as_mut() else { return };
        let a = &mut self.applied;

        let prog = p.program.value().clamp(0, max_program());
        let program_changed = prog != a.program;
        if program_changed {
            let fs = (self.sample_rate as f64).clamp(8_000.0, 384_000.0);
            nih_plug::util::permit_alloc(|| Self::load_program_into(suite, prog as usize, fs));
            a.program = prog;
        }
        // A fresh engine forgets its CCs, so everything is re-sent after a program change.
        let all = force || program_changed;

        let send = |slot: &mut u8, v: u8, cc: u8, suite: &mut Suite| {
            if all || *slot != v {
                *slot = v;
                suite.cc(cc, v);
            }
        };
        send(&mut a.expr, cc7(p.expression.value()), 11, suite);
        send(&mut a.modw, cc7(p.mod_wheel.value()), 1, suite);
        send(&mut a.wear, cc7(p.wear.value()), CC_WEAR, suite);
        let trims = [
            p.wear_tuning.value(),
            p.wear_exciter.value(),
            p.wear_loss.value(),
            p.wear_noise.value(),
            p.wear_structure.value(),
        ];
        for (i, t) in trims.into_iter().enumerate() {
            send(&mut a.trims[i], cc7(t), CC_WEAR_TRIM0 + i as u8, suite);
        }
        send(&mut a.seed, p.wear_seed.value().clamp(0, 127) as u8, CC_WEAR_SEED, suite);
        send(&mut a.vel, cc7(p.velocity_curve.value()), CC_VELOCITY_CURVE, suite);
        let t = p.temperament.value().clamp(0, 5) as u16;
        send(&mut a.temper, ((t * 128 + 10) / 6).min(127) as u8, CC_TEMPERAMENT, suite);

        let room = cc7(p.room.value());
        if all || a.room != room {
            a.room = room;
            suite.cc(91, room);
            let id = suite
                .engine()
                .controls()
                .iter()
                .find(|c| matches!(c.id, "room" | "reverb" | "room_mix" | "reverb_mix"))
                .map(|c| c.id);
            if let Some(id) = id {
                suite.engine_mut().set_control(id, room as f64 / 127.0);
            }
        }

        let a4 = p.tuning_a4.value();
        if all || a.a4_bits != a4.to_bits() {
            a.a4_bits = a4.to_bits();
            suite.cc(CC_TUNING_A4, cc7((a4 - 392.0) / 74.0));
            suite.engine_mut().set_tuning_hz(a4 as f64);
        }

        let mpe = p.mpe_members.value().clamp(0, 15) as u8;
        if all || a.mpe != mpe {
            a.mpe = mpe;
            suite.set_mpe(mpe);
        }
    }

    fn handle_event(&mut self, ev: NoteEvent<()>) {
        let Some(suite) = self.suite.as_mut() else { return };
        match ev {
            // Per-note expressions go straight to the engine, as in the CLAP shell.
            NoteEvent::PolyTuning { note, tuning, .. } => {
                suite.engine_mut().note_bend(note, tuning as f64)
            }
            NoteEvent::PolyBrightness { note, brightness, .. } => {
                suite.engine_mut().note_timbre(note, brightness.clamp(0.0, 1.0) as f64)
            }
            NoteEvent::PolyPressure { note, pressure, .. } => {
                suite.engine_mut().poly_pressure(note, pressure.clamp(0.0, 1.0) as f64)
            }
            NoteEvent::Choke { note, channel, .. } => suite.midi(&[0x80 | (channel & 15), note, 127]),
            other => {
                if let Some(nih_plug::midi::MidiResult::Basic(bytes)) = other.as_midi() {
                    suite.midi(&bytes);
                }
            }
        }
    }
}

impl Plugin for Pms {
    const NAME: &'static str = "PMS Physical Modeling Suite";
    const VENDOR: &'static str = "Xirtus";
    const URL: &'static str = "https://github.com/xirtus";
    const EMAIL: &'static str = "";
    const VERSION: &'static str = env!("CARGO_PKG_VERSION");

    const AUDIO_IO_LAYOUTS: &'static [AudioIOLayout] = &[AudioIOLayout {
        main_input_channels: None,
        main_output_channels: NonZeroU32::new(2),
        ..AudioIOLayout::const_default()
    }];

    const MIDI_INPUT: MidiConfig = MidiConfig::MidiCCs;
    const SAMPLE_ACCURATE_AUTOMATION: bool = true;

    type SysExMessage = ();
    type BackgroundTask = ();

    fn params(&self) -> Arc<dyn Params> {
        self.params.clone()
    }

    fn initialize(
        &mut self,
        _layout: &AudioIOLayout,
        buffer_config: &BufferConfig,
        _context: &mut impl InitContext<Self>,
    ) -> bool {
        self.sample_rate = buffer_config.sample_rate;
        let prog = self.params.program.value().clamp(0, max_program()) as usize;
        let fs = (self.sample_rate as f64).clamp(8_000.0, 384_000.0);
        self.suite = Self::build_suite_for_program(prog, fs);
        self.applied = Applied { program: prog as i32, ..Default::default() };
        self.sync_params(true);
        self.suite.is_some()
    }

    fn reset(&mut self) {
        if let Some(s) = self.suite.as_mut() {
            s.panic();
        }
    }

    fn process(
        &mut self,
        buffer: &mut Buffer,
        _aux: &mut AuxiliaryBuffers,
        context: &mut impl ProcessContext<Self>,
    ) -> ProcessStatus {
        let frames = buffer.samples();
        let outs = buffer.as_slice();
        let (l, r) = outs.split_at_mut(1);
        let (l, r) = (&mut *l[0], &mut *r[0]);

        // Render between events so every note and CC lands on its own sample.
        let mut cursor = 0usize;
        while let Some(ev) = context.next_event() {
            let at = (ev.timing() as usize).min(frames);
            if at > cursor {
                self.sync_params(false);
                if let Some(s) = self.suite.as_mut() {
                    s.render(&mut l[cursor..at], &mut r[cursor..at]);
                }
                cursor = at;
            }
            self.handle_event(ev);
        }
        if cursor < frames {
            self.sync_params(false);
            if let Some(s) = self.suite.as_mut() {
                s.render(&mut l[cursor..frames], &mut r[cursor..frames]);
            }
        }

        for i in 0..frames {
            let g = self.params.output_gain.smoothed.next();
            l[i] *= g;
            r[i] *= g;
        }
        ProcessStatus::KeepAlive
    }
}

impl ClapPlugin for Pms {
    const CLAP_ID: &'static str = "org.xirtus.pms.suite.nih";
    const CLAP_DESCRIPTION: Option<&'static str> =
        Some("Physical modeling strings, winds, brass, keys, drums and world instruments");
    const CLAP_MANUAL_URL: Option<&'static str> = None;
    const CLAP_SUPPORT_URL: Option<&'static str> = None;
    const CLAP_FEATURES: &'static [ClapFeature] = &[
        ClapFeature::Instrument,
        ClapFeature::Synthesizer,
        ClapFeature::Stereo,
    ];
    const CLAP_POLY_MODULATION_CONFIG: Option<PolyModulationConfig> = None;
}

impl Vst3Plugin for Pms {
    const VST3_CLASS_ID: [u8; 16] = *b"XirtusPMSSuite01";
    const VST3_SUBCATEGORIES: &'static [Vst3SubCategory] =
        &[Vst3SubCategory::Instrument, Vst3SubCategory::Synth];
}

nih_export_clap!(Pms);
nih_export_vst3!(Pms);

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn choir_programs_indexed_after_catalog() {
        assert_eq!(CATALOG.len(), 100);
        assert_eq!(max_program(), 101);
        assert_eq!(program_name(100), Some("Choir Section"));
        assert_eq!(program_name(101), Some("SATB Choir"));
        assert_eq!(find_program("Choir Section"), Some(100));
        assert_eq!(find_program("choir_section"), Some(100));
        assert_eq!(find_program("SATB Choir"), Some(101));
        assert_eq!(find_program("satb_choir"), Some(101));
    }

    #[test]
    fn choir_programs_instantiate_and_render_finite_audio() {
        let fs = 48_000.0;
        for (prog, notes) in [(100usize, &[69u8][..]), (101usize, &[48, 55, 64, 72][..])] {
            let mut suite = Pms::build_suite_for_program(prog, fs)
                .unwrap_or_else(|| panic!("program {prog} failed to build"));
            for &note in notes {
                suite.midi(&[0x90, note, 100]);
            }
            let n = 48_000 / 2;
            let (mut l, mut r) = (vec![0.0f32; n], vec![0.0f32; n]);
            for (cl, cr) in l.chunks_mut(256).zip(r.chunks_mut(256)) {
                suite.render(cl, cr);
            }
            assert!(
                l.iter().chain(&r).all(|v| v.is_finite() && v.abs() < 4.0),
                "non-finite or clipped audio for program {prog}"
            );
            let rms = (l.iter().map(|v| v * v).sum::<f32>() / n as f32).sqrt();
            assert!(rms > 1e-4, "program {prog} rendered silence (rms={rms})");
        }
    }
}
