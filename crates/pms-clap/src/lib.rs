//! PMS Physical Modeling Suite — Pure-Rust C-ABI CLAP 1.2 Instrument Plugin (`pms-clap`).
//!
//! Zero external crates and zero C++: implements the official CLAP 1.2 C ABI
//! (`clap_entry`, `clap_plugin_factory`, `clap_plugin`, `clap.audio-ports`,
//! `clap.note-ports`, `clap.params`, `clap.state`) wrapping [`pms_education::Suite`]
//! with all 73 calibrated physical-modeling instruments across 11 families.

use core::ffi::{c_char, c_void, CStr};
use core::ptr;
use std::boxed::Box;

use pms_education::player_state::ExpressionMode;
use pms_education::suite::{
    Suite, CATALOG, CC_TEMPERAMENT, CC_TUNING_A4, CC_VELOCITY_CURVE, CC_WEAR, CC_WEAR_SEED,
    CC_WEAR_TRIM0,
};

// ============================================================================
// Minimal CLAP 1.2 C ABI definitions (zero external crate dependencies)
// ============================================================================

#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ClapVersion {
    pub major: u32,
    pub minor: u32,
    pub revision: u32,
}

pub const CLAP_VERSION: ClapVersion = ClapVersion {
    major: 1,
    minor: 2,
    revision: 0,
};

const CLAP_EVENT_NOTE_ON: u16 = 0;
const CLAP_EVENT_NOTE_OFF: u16 = 1;
const CLAP_EVENT_NOTE_CHOKE: u16 = 2;
const CLAP_EVENT_NOTE_EXPRESSION: u16 = 4;
const CLAP_EVENT_PARAM_VALUE: u16 = 5;
const CLAP_EVENT_MIDI: u16 = 10;

const CLAP_NOTE_EXPRESSION_TUNING: i32 = 2;
const CLAP_NOTE_EXPRESSION_BRIGHTNESS: i32 = 4;
const CLAP_NOTE_EXPRESSION_PRESSURE: i32 = 5;

const CLAP_PROCESS_CONTINUE: i32 = 1;
const CLAP_AUDIO_PORT_IS_MAIN: u32 = 1 << 0;
const CLAP_NOTE_DIALECT_CLAP: u32 = 1 << 0;
const CLAP_NOTE_DIALECT_MIDI: u32 = 1 << 1;
const CLAP_PARAM_IS_STEPPED: u32 = 1 << 0;
const CLAP_PARAM_IS_AUTOMATABLE: u32 = 1 << 1;

const PLUGIN_ID_BYTES: &[u8] = b"org.xirtus.pms.suite";

#[repr(C)]
pub struct ClapPluginEntry {
    pub clap_version: ClapVersion,
    pub init: Option<unsafe extern "C" fn(plugin_path: *const c_char) -> bool>,
    pub deinit: Option<unsafe extern "C" fn()>,
    pub get_factory: Option<unsafe extern "C" fn(factory_id: *const c_char) -> *const c_void>,
}

#[repr(C)]
pub struct ClapPluginDescriptor {
    pub clap_version: ClapVersion,
    pub id: *const c_char,
    pub name: *const c_char,
    pub vendor: *const c_char,
    pub url: *const c_char,
    pub manual_url: *const c_char,
    pub support_url: *const c_char,
    pub version: *const c_char,
    pub description: *const c_char,
    pub features: *const *const c_char,
}
unsafe impl Sync for ClapPluginDescriptor {}

#[repr(C)]
pub struct ClapHost {
    pub clap_version: ClapVersion,
    pub host_data: *mut c_void,
    pub name: *const c_char,
    pub vendor: *const c_char,
    pub url: *const c_char,
    pub version: *const c_char,
    pub get_extension: Option<unsafe extern "C" fn(*const ClapHost, *const c_char) -> *const c_void>,
    pub request_restart: Option<unsafe extern "C" fn(*const ClapHost)>,
    pub request_process: Option<unsafe extern "C" fn(*const ClapHost)>,
    pub request_callback: Option<unsafe extern "C" fn(*const ClapHost)>,
}

#[repr(C)]
pub struct ClapPluginFactory {
    pub get_plugin_count: Option<unsafe extern "C" fn(*const ClapPluginFactory) -> u32>,
    pub get_plugin_descriptor:
        Option<unsafe extern "C" fn(*const ClapPluginFactory, u32) -> *const ClapPluginDescriptor>,
    pub create_plugin: Option<
        unsafe extern "C" fn(
            *const ClapPluginFactory,
            *const ClapHost,
            *const c_char,
        ) -> *const ClapPlugin,
    >,
}
unsafe impl Sync for ClapPluginFactory {}

#[repr(C)]
pub struct ClapAudioBuffer {
    pub data32: *mut *mut f32,
    pub data64: *mut *mut f64,
    pub channel_count: u32,
    pub latency: u32,
    pub constant_mask: u64,
}

#[repr(C)]
pub struct ClapEventHeader {
    pub size: u32,
    pub time: u32,
    pub space_id: u16,
    pub event_type: u16,
    pub flags: u32,
}

#[repr(C)]
pub struct ClapEventNote {
    pub header: ClapEventHeader,
    pub note_id: i32,
    pub port_index: i16,
    pub channel: i16,
    pub key: i16,
    pub velocity: f64,
}

#[repr(C)]
pub struct ClapEventNoteExpression {
    pub header: ClapEventHeader,
    pub expression_id: i32,
    pub note_id: i32,
    pub port_index: i16,
    pub channel: i16,
    pub key: i16,
    pub value: f64,
}

#[repr(C)]
pub struct ClapEventParamValue {
    pub header: ClapEventHeader,
    pub param_id: u32,
    pub cookie: *mut c_void,
    pub note_id: i32,
    pub port_index: i16,
    pub channel: i16,
    pub key: i16,
    pub value: f64,
}

#[repr(C)]
pub struct ClapEventMidi {
    pub header: ClapEventHeader,
    pub port_index: u16,
    pub data: [u8; 3],
}

#[repr(C)]
pub struct ClapInputEvents {
    pub ctx: *mut c_void,
    pub size: Option<unsafe extern "C" fn(*const ClapInputEvents) -> u32>,
    pub get: Option<unsafe extern "C" fn(*const ClapInputEvents, u32) -> *const ClapEventHeader>,
}

#[repr(C)]
pub struct ClapOutputEvents {
    pub ctx: *mut c_void,
    pub try_push:
        Option<unsafe extern "C" fn(*const ClapOutputEvents, *const ClapEventHeader) -> bool>,
}

#[repr(C)]
pub struct ClapProcess {
    pub steady_time: i64,
    pub frames_count: u32,
    pub transport: *const c_void,
    pub audio_inputs: *const ClapAudioBuffer,
    pub audio_outputs: *mut ClapAudioBuffer,
    pub audio_inputs_count: u32,
    pub audio_outputs_count: u32,
    pub in_events: *const ClapInputEvents,
    pub out_events: *const ClapOutputEvents,
}

#[repr(C)]
pub struct ClapPlugin {
    pub desc: *const ClapPluginDescriptor,
    pub plugin_data: *mut c_void,
    pub init: Option<unsafe extern "C" fn(*const ClapPlugin) -> bool>,
    pub destroy: Option<unsafe extern "C" fn(*const ClapPlugin)>,
    pub activate: Option<unsafe extern "C" fn(*const ClapPlugin, f64, u32, u32) -> bool>,
    pub deactivate: Option<unsafe extern "C" fn(*const ClapPlugin)>,
    pub start_processing: Option<unsafe extern "C" fn(*const ClapPlugin) -> bool>,
    pub stop_processing: Option<unsafe extern "C" fn(*const ClapPlugin)>,
    pub reset: Option<unsafe extern "C" fn(*const ClapPlugin)>,
    pub process: Option<unsafe extern "C" fn(*const ClapPlugin, *const ClapProcess) -> i32>,
    pub get_extension:
        Option<unsafe extern "C" fn(*const ClapPlugin, *const c_char) -> *const c_void>,
    pub on_main_thread: Option<unsafe extern "C" fn(*const ClapPlugin)>,
}

#[repr(C)]
pub struct ClapAudioPortInfo {
    pub id: u32,
    pub name: [c_char; 256],
    pub flags: u32,
    pub channel_count: u32,
    pub port_type: *const c_char,
    pub in_place_pair: u32,
}

#[repr(C)]
pub struct ClapPluginAudioPorts {
    pub count: Option<unsafe extern "C" fn(*const ClapPlugin, bool) -> u32>,
    pub get:
        Option<unsafe extern "C" fn(*const ClapPlugin, u32, bool, *mut ClapAudioPortInfo) -> bool>,
}
unsafe impl Sync for ClapPluginAudioPorts {}

#[repr(C)]
pub struct ClapNotePortInfo {
    pub id: u32,
    pub supported_dialects: u32,
    pub preferred_dialect: u32,
    pub name: [c_char; 256],
}

#[repr(C)]
pub struct ClapPluginNotePorts {
    pub count: Option<unsafe extern "C" fn(*const ClapPlugin, bool) -> u32>,
    pub get:
        Option<unsafe extern "C" fn(*const ClapPlugin, u32, bool, *mut ClapNotePortInfo) -> bool>,
}
unsafe impl Sync for ClapPluginNotePorts {}

#[repr(C)]
pub struct ClapParamInfo {
    pub id: u32,
    pub flags: u32,
    pub cookie: *mut c_void,
    pub name: [c_char; 256],
    pub module: [c_char; 1024],
    pub min_value: f64,
    pub max_value: f64,
    pub default_value: f64,
}

#[repr(C)]
pub struct ClapPluginParams {
    pub count: Option<unsafe extern "C" fn(*const ClapPlugin) -> u32>,
    pub get_info: Option<unsafe extern "C" fn(*const ClapPlugin, u32, *mut ClapParamInfo) -> bool>,
    pub get_value: Option<unsafe extern "C" fn(*const ClapPlugin, u32, *mut f64) -> bool>,
    pub value_to_text:
        Option<unsafe extern "C" fn(*const ClapPlugin, u32, f64, *mut c_char, u32) -> bool>,
    pub text_to_value:
        Option<unsafe extern "C" fn(*const ClapPlugin, u32, *const c_char, *mut f64) -> bool>,
    pub flush: Option<
        unsafe extern "C" fn(*const ClapPlugin, *const ClapInputEvents, *const ClapOutputEvents),
    >,
}
unsafe impl Sync for ClapPluginParams {}

#[repr(C)]
pub struct ClapOStream {
    pub ctx: *mut c_void,
    pub write: Option<unsafe extern "C" fn(*const ClapOStream, *const c_void, u64) -> i64>,
}

#[repr(C)]
pub struct ClapIStream {
    pub ctx: *mut c_void,
    pub read: Option<unsafe extern "C" fn(*const ClapIStream, *mut c_void, u64) -> i64>,
}

#[repr(C)]
pub struct ClapPluginState {
    pub save: Option<unsafe extern "C" fn(*const ClapPlugin, *const ClapOStream) -> bool>,
    pub load: Option<unsafe extern "C" fn(*const ClapPlugin, *const ClapIStream) -> bool>,
}
unsafe impl Sync for ClapPluginState {}

// ============================================================================
// Parameter Table (15 Suite-Wide Parameters)
// ============================================================================

const PARAM_PROGRAM: usize = 0;
const PARAM_EXPRESSION: usize = 1;
const PARAM_MOD_WHEEL: usize = 2;
const PARAM_ROOM: usize = 3;
const PARAM_WEAR: usize = 4;
const PARAM_WEAR_TUNING: usize = 5;
const PARAM_WEAR_EXCITER: usize = 6;
const PARAM_WEAR_LOSS: usize = 7;
const PARAM_WEAR_NOISE: usize = 8;
const PARAM_WEAR_STRUCTURE: usize = 9;
const PARAM_WEAR_SEED: usize = 10;
const PARAM_TUNING_A4: usize = 11;
const PARAM_TEMPERAMENT: usize = 12;
const PARAM_VELOCITY_CURVE: usize = 13;
const PARAM_MPE_MEMBERS: usize = 14;
const PARAM_VIRTUAL_PLAYER: usize = 15;
const PARAM_EXPRESSION_MODE: usize = 16;
const PARAM_COUNT: usize = 17;

struct ParamMeta {
    name: &'static str,
    module: &'static str,
    min: f64,
    max: f64,
    default: f64,
    stepped: bool,
}

const EXPRESSION_MODE_NAMES: [&str; 3] = ["Auto", "Hybrid", "Manual"];

const TEMPERAMENT_NAMES: [&str; 6] = [
    "Equal (12-TET)",
    "Just Major",
    "Pythagorean",
    "Maqam Rast",
    "Maqam Bayati",
    "Maqam Hijaz",
];

fn param_meta(idx: usize) -> Option<ParamMeta> {
    let max_prog = CATALOG.len().saturating_sub(1) as f64;
    Some(match idx {
        PARAM_PROGRAM => ParamMeta {
            name: "Program",
            module: "Instrument",
            min: 0.0,
            max: max_prog,
            default: 0.0,
            stepped: true,
        },
        PARAM_EXPRESSION => ParamMeta {
            name: "Expression",
            module: "Performance",
            min: 0.0,
            max: 1.0,
            default: 0.85,
            stepped: false,
        },
        PARAM_MOD_WHEEL => ParamMeta {
            name: "Vibrato / Mod",
            module: "Performance",
            min: 0.0,
            max: 1.0,
            default: 0.0,
            stepped: false,
        },
        PARAM_ROOM => ParamMeta {
            name: "Room / Reverb",
            module: "Space",
            min: 0.0,
            max: 1.0,
            default: 0.25,
            stepped: false,
        },
        PARAM_WEAR => ParamMeta {
            name: "Wear (Master)",
            module: "Wear",
            min: 0.0,
            max: 1.0,
            default: 0.0,
            stepped: false,
        },
        PARAM_WEAR_TUNING => ParamMeta {
            name: "Wear: Tuning",
            module: "Wear",
            min: 0.0,
            max: 1.0,
            default: 0.5,
            stepped: false,
        },
        PARAM_WEAR_EXCITER => ParamMeta {
            name: "Wear: Exciter",
            module: "Wear",
            min: 0.0,
            max: 1.0,
            default: 0.5,
            stepped: false,
        },
        PARAM_WEAR_LOSS => ParamMeta {
            name: "Wear: Loss",
            module: "Wear",
            min: 0.0,
            max: 1.0,
            default: 0.5,
            stepped: false,
        },
        PARAM_WEAR_NOISE => ParamMeta {
            name: "Wear: Noise",
            module: "Wear",
            min: 0.0,
            max: 1.0,
            default: 0.5,
            stepped: false,
        },
        PARAM_WEAR_STRUCTURE => ParamMeta {
            name: "Wear: Structure",
            module: "Wear",
            min: 0.0,
            max: 1.0,
            default: 0.5,
            stepped: false,
        },
        PARAM_WEAR_SEED => ParamMeta {
            name: "Wear: Unit Seed",
            module: "Wear",
            min: 0.0,
            max: 127.0,
            default: 0.0,
            stepped: true,
        },
        PARAM_TUNING_A4 => ParamMeta {
            name: "A4 Tuning (Hz)",
            module: "Tuning",
            min: 392.0,
            max: 466.0,
            default: 440.0,
            stepped: false,
        },
        PARAM_TEMPERAMENT => ParamMeta {
            name: "Temperament",
            module: "Tuning",
            min: 0.0,
            max: 5.0,
            default: 0.0,
            stepped: true,
        },
        PARAM_VELOCITY_CURVE => ParamMeta {
            name: "Velocity Curve",
            module: "Performance",
            min: 0.0,
            max: 1.0,
            default: 0.5,
            stepped: false,
        },
        PARAM_MPE_MEMBERS => ParamMeta {
            name: "MPE Channels",
            module: "MIDI / MPE",
            min: 0.0,
            max: 15.0,
            default: 0.0,
            stepped: true,
        },
        PARAM_VIRTUAL_PLAYER => ParamMeta {
            name: "Virtual Player",
            module: "Performance",
            min: 0.0,
            max: 1.0,
            default: 0.75,
            stepped: false,
        },
        PARAM_EXPRESSION_MODE => ParamMeta {
            name: "Expression Mode",
            module: "Performance",
            min: 0.0,
            max: 2.0,
            default: 1.0,
            stepped: true,
        },
        _ => return None,
    })
}

// ============================================================================
// Plugin Instance State
// ============================================================================

struct PmsClapInstance {
    suite: Suite,
    sample_rate: f64,
    param_cache: [f64; PARAM_COUNT],
}

impl PmsClapInstance {
    fn new(sample_rate: f64) -> Self {
        let fs = sample_rate.clamp(8_000.0, 384_000.0);
        let first_id = CATALOG.first().map(|d| d.id).unwrap_or("solo_violin");
        let suite = Suite::new(first_id, fs, 2026).expect("CATALOG must contain at least one instrument");
        let mut param_cache = [0.0; PARAM_COUNT];
        for (i, slot) in param_cache.iter_mut().enumerate() {
            if let Some(m) = param_meta(i) {
                *slot = m.default;
            }
        }
        let mut inst = Self {
            suite,
            sample_rate: fs,
            param_cache,
        };
        inst.apply_all_params_except_program();
        inst
    }

    fn rebuild_at_rate(&mut self, sample_rate: f64) {
        self.sample_rate = sample_rate.clamp(8_000.0, 384_000.0);
        let prog = (self.param_cache[PARAM_PROGRAM].round() as usize).min(CATALOG.len() - 1);
        let id = CATALOG[prog].id;
        if let Some(s) = Suite::new(id, self.sample_rate, 2026) {
            self.suite = s;
        }
        self.apply_all_params_except_program();
    }

    fn apply_all_params_except_program(&mut self) {
        for idx in 1..PARAM_COUNT {
            let v = self.param_cache[idx];
            self.apply_param(idx, v);
        }
    }

    fn apply_room(&mut self, norm: f64) {
        let v = norm.clamp(0.0, 1.0);
        let cc_val = (v * 127.0).round().clamp(0.0, 127.0) as u8;
        self.suite.cc(91, cc_val);
        // Also try engine-specific room/reverb controls when present.
        let mut matched: Option<&'static str> = None;
        for c in self.suite.engine().controls() {
            if c.id == "room" || c.id == "reverb" || c.id == "room_mix" || c.id == "reverb_mix" {
                matched = Some(c.id);
                break;
            }
        }
        if let Some(id) = matched {
            self.suite.engine_mut().set_control(id, v);
        }
    }

    fn apply_param(&mut self, idx: usize, raw_value: f64) {
        let Some(meta) = param_meta(idx) else { return };
        let val = raw_value.clamp(meta.min, meta.max);
        self.param_cache[idx] = val;

        match idx {
            PARAM_PROGRAM => {
                let prog = (val.round() as usize).min(CATALOG.len() - 1);
                if self.suite.def().id != CATALOG[prog].id {
                    self.suite.load(&CATALOG[prog]);
                    // Re-apply performance/space parameters that are per-engine.
                    let expr = self.param_cache[PARAM_EXPRESSION];
                    let modw = self.param_cache[PARAM_MOD_WHEEL];
                    let room = self.param_cache[PARAM_ROOM];
                    let vp = self.param_cache[PARAM_VIRTUAL_PLAYER];
                    let em = self.param_cache[PARAM_EXPRESSION_MODE];
                    self.suite.cc(11, (expr * 127.0).round().clamp(0.0, 127.0) as u8);
                    self.suite.cc(1, (modw * 127.0).round().clamp(0.0, 127.0) as u8);
                    self.apply_room(room);
                    self.suite.engine_mut().set_control("virtual_player", vp);
                    self.suite
                        .engine_mut()
                        .set_control("expression_mode", (em.round().clamp(0.0, 2.0)) / 2.0);
                }
            }
            PARAM_EXPRESSION => {
                self.suite.cc(11, (val * 127.0).round().clamp(0.0, 127.0) as u8);
            }
            PARAM_MOD_WHEEL => {
                self.suite.cc(1, (val * 127.0).round().clamp(0.0, 127.0) as u8);
            }
            PARAM_ROOM => {
                self.apply_room(val);
            }
            PARAM_WEAR => {
                self.suite.cc(CC_WEAR, (val * 127.0).round().clamp(0.0, 127.0) as u8);
            }
            PARAM_WEAR_TUNING..=PARAM_WEAR_STRUCTURE => {
                let domain = (idx - PARAM_WEAR_TUNING) as u8;
                self.suite.cc(
                    CC_WEAR_TRIM0 + domain,
                    (val * 127.0).round().clamp(0.0, 127.0) as u8,
                );
            }
            PARAM_WEAR_SEED => {
                self.suite.cc(CC_WEAR_SEED, val.round().clamp(0.0, 127.0) as u8);
            }
            PARAM_TUNING_A4 => {
                let norm = ((val - 392.0) / 74.0).clamp(0.0, 1.0);
                self.suite.cc(CC_TUNING_A4, (norm * 127.0).round().clamp(0.0, 127.0) as u8);
                if (val - 440.0).abs() > 1e-6 {
                    self.suite.engine_mut().set_tuning_hz(val);
                }
            }
            PARAM_TEMPERAMENT => {
                let t = val.round().clamp(0.0, 5.0) as u8;
                // Map 0..5 cleanly into the 6 buckets of Suite::universal(CC_TEMPERAMENT).
                let cc_v = ((t as u16 * 128 + 10) / 6).min(127) as u8;
                self.suite.cc(CC_TEMPERAMENT, cc_v);
            }
            PARAM_VELOCITY_CURVE => {
                self.suite.cc(
                    CC_VELOCITY_CURVE,
                    (val * 127.0).round().clamp(0.0, 127.0) as u8,
                );
            }
            PARAM_MPE_MEMBERS => {
                self.suite.set_mpe(val.round().clamp(0.0, 15.0) as u8);
            }
            PARAM_VIRTUAL_PLAYER => {
                self.suite.engine_mut().set_control("virtual_player", val);
            }
            PARAM_EXPRESSION_MODE => {
                let mode_idx = val.round().clamp(0.0, 2.0);
                self.param_cache[PARAM_EXPRESSION_MODE] = mode_idx;
                let _mode = match mode_idx as usize {
                    0 => ExpressionMode::Auto,
                    1 => ExpressionMode::Hybrid,
                    _ => ExpressionMode::Manual,
                };
                self.suite
                    .engine_mut()
                    .set_control("expression_mode", mode_idx / 2.0);
            }
            _ => {}
        }
    }

    unsafe fn dispatch_event(&mut self, hdr: *const ClapEventHeader) {
        if hdr.is_null() || (*hdr).space_id != 0 {
            return;
        }
        match (*hdr).event_type {
            CLAP_EVENT_NOTE_ON => {
                let ev = &*(hdr as *const ClapEventNote);
                let ch = (ev.channel.clamp(0, 15) as u8) & 0x0F;
                let key = ev.key.clamp(0, 127) as u8;
                let vel = (ev.velocity.clamp(0.0, 1.0) * 127.0).round().clamp(1.0, 127.0) as u8;
                self.suite.midi(&[0x90 | ch, key, vel]);
            }
            CLAP_EVENT_NOTE_OFF => {
                let ev = &*(hdr as *const ClapEventNote);
                let ch = (ev.channel.clamp(0, 15) as u8) & 0x0F;
                let key = ev.key.clamp(0, 127) as u8;
                let rel_vel = (ev.velocity.clamp(0.0, 1.0) * 127.0).round().clamp(0.0, 127.0) as u8;
                self.suite.midi(&[0x80 | ch, key, rel_vel]);
            }
            CLAP_EVENT_NOTE_CHOKE => {
                let ev = &*(hdr as *const ClapEventNote);
                let ch = (ev.channel.clamp(0, 15) as u8) & 0x0F;
                let key = ev.key.clamp(0, 127) as u8;
                self.suite.midi(&[0x80 | ch, key, 127]);
            }
            CLAP_EVENT_NOTE_EXPRESSION => {
                let ev = &*(hdr as *const ClapEventNoteExpression);
                let key = ev.key.clamp(0, 127) as u8;
                match ev.expression_id {
                    CLAP_NOTE_EXPRESSION_TUNING => {
                        self.suite.engine_mut().note_bend(key, ev.value);
                    }
                    CLAP_NOTE_EXPRESSION_BRIGHTNESS => {
                        self.suite.engine_mut().note_timbre(key, ev.value.clamp(0.0, 1.0));
                    }
                    CLAP_NOTE_EXPRESSION_PRESSURE => {
                        self.suite.engine_mut().poly_pressure(key, ev.value.clamp(0.0, 1.0));
                    }
                    _ => {}
                }
            }
            CLAP_EVENT_PARAM_VALUE => {
                let ev = &*(hdr as *const ClapEventParamValue);
                self.apply_param(ev.param_id as usize, ev.value);
            }
            CLAP_EVENT_MIDI => {
                let ev = &*(hdr as *const ClapEventMidi);
                self.suite.midi(&ev.data);
                if (ev.data[0] & 0xF0) == 0xC0 {
                    let prog = (ev.data[1] & 0x7F) as usize;
                    if prog < CATALOG.len() {
                        self.param_cache[PARAM_PROGRAM] = prog as f64;
                    }
                }
            }
            _ => {}
        }
    }
}

fn copy_str_to_c_buf(src: &str, dst: &mut [c_char]) {
    let bytes = src.as_bytes();
    let n = bytes.len().min(dst.len().saturating_sub(1));
    for i in 0..n {
        dst[i] = bytes[i] as c_char;
    }
    if !dst.is_empty() {
        dst[n] = 0;
    }
}

// ============================================================================
// CLAP Extension Callbacks
// ============================================================================

unsafe extern "C" fn audio_ports_count(_plugin: *const ClapPlugin, is_input: bool) -> u32 {
    if is_input { 0 } else { 1 }
}

unsafe extern "C" fn audio_ports_get(
    _plugin: *const ClapPlugin,
    index: u32,
    is_input: bool,
    info: *mut ClapAudioPortInfo,
) -> bool {
    if is_input || index != 0 || info.is_null() {
        return false;
    }
    let out = &mut *info;
    out.id = 0;
    copy_str_to_c_buf("Main Stereo Out", &mut out.name);
    out.flags = CLAP_AUDIO_PORT_IS_MAIN;
    out.channel_count = 2;
    out.port_type = b"stereo\0".as_ptr() as *const c_char;
    out.in_place_pair = u32::MAX;
    true
}

static AUDIO_PORTS_EXT: ClapPluginAudioPorts = ClapPluginAudioPorts {
    count: Some(audio_ports_count),
    get: Some(audio_ports_get),
};

unsafe extern "C" fn note_ports_count(_plugin: *const ClapPlugin, is_input: bool) -> u32 {
    if is_input { 1 } else { 0 }
}

unsafe extern "C" fn note_ports_get(
    _plugin: *const ClapPlugin,
    index: u32,
    is_input: bool,
    info: *mut ClapNotePortInfo,
) -> bool {
    if !is_input || index != 0 || info.is_null() {
        return false;
    }
    let out = &mut *info;
    out.id = 0;
    out.supported_dialects = CLAP_NOTE_DIALECT_CLAP | CLAP_NOTE_DIALECT_MIDI;
    out.preferred_dialect = CLAP_NOTE_DIALECT_MIDI;
    copy_str_to_c_buf("MIDI / MPE / CLAP Note In", &mut out.name);
    true
}

static NOTE_PORTS_EXT: ClapPluginNotePorts = ClapPluginNotePorts {
    count: Some(note_ports_count),
    get: Some(note_ports_get),
};

unsafe extern "C" fn params_count(_plugin: *const ClapPlugin) -> u32 {
    PARAM_COUNT as u32
}

unsafe extern "C" fn params_get_info(
    _plugin: *const ClapPlugin,
    index: u32,
    info: *mut ClapParamInfo,
) -> bool {
    if info.is_null() {
        return false;
    }
    let Some(meta) = param_meta(index as usize) else {
        return false;
    };
    let out = &mut *info;
    out.id = index;
    out.flags = CLAP_PARAM_IS_AUTOMATABLE | if meta.stepped { CLAP_PARAM_IS_STEPPED } else { 0 };
    out.cookie = ptr::null_mut();
    copy_str_to_c_buf(meta.name, &mut out.name);
    copy_str_to_c_buf(meta.module, &mut out.module);
    out.min_value = meta.min;
    out.max_value = meta.max;
    out.default_value = meta.default;
    true
}

unsafe extern "C" fn params_get_value(
    plugin: *const ClapPlugin,
    param_id: u32,
    out_value: *mut f64,
) -> bool {
    if plugin.is_null() || (*plugin).plugin_data.is_null() || out_value.is_null() {
        return false;
    }
    let idx = param_id as usize;
    if idx >= PARAM_COUNT {
        return false;
    }
    let inst = &*((*plugin).plugin_data as *const PmsClapInstance);
    *out_value = inst.param_cache[idx];
    true
}

unsafe extern "C" fn params_value_to_text(
    _plugin: *const ClapPlugin,
    param_id: u32,
    value: f64,
    out_buf: *mut c_char,
    out_cap: u32,
) -> bool {
    if out_buf.is_null() || out_cap == 0 {
        return false;
    }
    let text = match param_id as usize {
        PARAM_PROGRAM => {
            let idx = (value.round() as usize).min(CATALOG.len() - 1);
            std::format!("{:02}: {}", idx, CATALOG[idx].name)
        }
        PARAM_WEAR_SEED => {
            let seed = 1 + value.round().clamp(0.0, 127.0) as u32;
            std::format!("Unit #{seed}")
        }
        PARAM_TUNING_A4 => std::format!("{value:.1} Hz"),
        PARAM_TEMPERAMENT => {
            let idx = (value.round() as usize).min(TEMPERAMENT_NAMES.len() - 1);
            std::string::String::from(TEMPERAMENT_NAMES[idx])
        }
        PARAM_MPE_MEMBERS => {
            let n = value.round().clamp(0.0, 15.0) as u8;
            if n == 0 {
                std::string::String::from("Off")
            } else {
                std::format!("{n} ch")
            }
        }
        PARAM_EXPRESSION_MODE => {
            let idx = (value.round() as usize).min(EXPRESSION_MODE_NAMES.len() - 1);
            std::string::String::from(EXPRESSION_MODE_NAMES[idx])
        }
        _ => std::format!("{:.1}%", value * 100.0),
    };
    let slice = core::slice::from_raw_parts_mut(out_buf, out_cap as usize);
    copy_str_to_c_buf(&text, slice);
    true
}

unsafe extern "C" fn params_text_to_value(
    _plugin: *const ClapPlugin,
    param_id: u32,
    text: *const c_char,
    out_val: *mut f64,
) -> bool {
    if text.is_null() || out_val.is_null() {
        return false;
    }
    let Some(meta) = param_meta(param_id as usize) else {
        return false;
    };
    let Ok(s) = CStr::from_ptr(text).to_str() else {
        return false;
    };
    let trimmed = s.trim();

    if param_id as usize == PARAM_EXPRESSION_MODE {
        if let Some((i, _)) = EXPRESSION_MODE_NAMES
            .iter()
            .enumerate()
            .find(|(_, name)| name.eq_ignore_ascii_case(trimmed))
        {
            *out_val = i as f64;
            return true;
        }
    }

    if param_id as usize == PARAM_PROGRAM {
        if let Some((i, _)) = CATALOG
            .iter()
            .enumerate()
            .find(|(_, d)| d.id.eq_ignore_ascii_case(trimmed) || d.name.eq_ignore_ascii_case(trimmed))
        {
            *out_val = i as f64;
            return true;
        }
    }

    let num_str = trimmed
        .trim_end_matches('%')
        .trim_end_matches("Hz")
        .trim_end_matches("ch")
        .trim();
    if let Ok(v) = num_str.parse::<f64>() {
        *out_val = if trimmed.contains('%') {
            (v / 100.0).clamp(meta.min, meta.max)
        } else {
            v.clamp(meta.min, meta.max)
        };
        return true;
    }
    false
}

unsafe extern "C" fn params_flush(
    plugin: *const ClapPlugin,
    in_events: *const ClapInputEvents,
    _out_events: *const ClapOutputEvents,
) {
    if plugin.is_null() || (*plugin).plugin_data.is_null() || in_events.is_null() {
        return;
    }
    let Some(size_fn) = (*in_events).size else { return };
    let Some(get_fn) = (*in_events).get else { return };
    let inst = &mut *((*plugin).plugin_data as *mut PmsClapInstance);
    let total = size_fn(in_events);
    for i in 0..total {
        let hdr = get_fn(in_events, i);
        inst.dispatch_event(hdr);
    }
}

static PARAMS_EXT: ClapPluginParams = ClapPluginParams {
    count: Some(params_count),
    get_info: Some(params_get_info),
    get_value: Some(params_get_value),
    value_to_text: Some(params_value_to_text),
    text_to_value: Some(params_text_to_value),
    flush: Some(params_flush),
};

// ============================================================================
// CLAP State Extension (Save / Load Parameter Snapshot)
// ============================================================================

const STATE_MAGIC: [u8; 4] = *b"PMS1";
const STATE_BYTES: usize = 4 + PARAM_COUNT * 8;

unsafe extern "C" fn state_save(plugin: *const ClapPlugin, stream: *const ClapOStream) -> bool {
    if plugin.is_null() || (*plugin).plugin_data.is_null() || stream.is_null() {
        return false;
    }
    let Some(write_fn) = (*stream).write else { return false };
    let inst = &*((*plugin).plugin_data as *const PmsClapInstance);
    let mut buf = [0u8; STATE_BYTES];
    buf[0..4].copy_from_slice(&STATE_MAGIC);
    for (i, &v) in inst.param_cache.iter().enumerate() {
        buf[4 + i * 8..4 + (i + 1) * 8].copy_from_slice(&v.to_le_bytes());
    }
    let mut offset = 0usize;
    while offset < STATE_BYTES {
        let written = write_fn(
            stream,
            buf[offset..].as_ptr() as *const c_void,
            (STATE_BYTES - offset) as u64,
        );
        if written <= 0 {
            return false;
        }
        offset += written as usize;
    }
    true
}

unsafe extern "C" fn state_load(plugin: *const ClapPlugin, stream: *const ClapIStream) -> bool {
    if plugin.is_null() || (*plugin).plugin_data.is_null() || stream.is_null() {
        return false;
    }
    let Some(read_fn) = (*stream).read else { return false };
    let mut buf = [0u8; STATE_BYTES];
    let mut offset = 0usize;
    while offset < STATE_BYTES {
        let n = read_fn(
            stream,
            buf[offset..].as_mut_ptr() as *mut c_void,
            (STATE_BYTES - offset) as u64,
        );
        if n <= 0 {
            return false;
        }
        offset += n as usize;
    }
    if buf[0..4] != STATE_MAGIC {
        return false;
    }
    let inst = &mut *((*plugin).plugin_data as *mut PmsClapInstance);
    for i in 0..PARAM_COUNT {
        let mut raw = [0u8; 8];
        raw.copy_from_slice(&buf[4 + i * 8..4 + (i + 1) * 8]);
        let v = f64::from_le_bytes(raw);
        if v.is_finite() {
            inst.apply_param(i, v);
        }
    }
    true
}

static STATE_EXT: ClapPluginState = ClapPluginState {
    save: Some(state_save),
    load: Some(state_load),
};

// ============================================================================
// CLAP Plugin Lifecycle & Factory Entry Point
// ============================================================================

unsafe extern "C" fn plugin_init(_plugin: *const ClapPlugin) -> bool {
    true
}

unsafe extern "C" fn plugin_destroy(plugin: *const ClapPlugin) {
    if plugin.is_null() {
        return;
    }
    if !(*plugin).plugin_data.is_null() {
        drop(Box::from_raw((*plugin).plugin_data as *mut PmsClapInstance));
    }
    drop(Box::from_raw(plugin as *mut ClapPlugin));
}

unsafe extern "C" fn plugin_activate(
    plugin: *const ClapPlugin,
    sample_rate: f64,
    _min_frames: u32,
    _max_frames: u32,
) -> bool {
    if plugin.is_null() || (*plugin).plugin_data.is_null() {
        return false;
    }
    let inst = &mut *((*plugin).plugin_data as *mut PmsClapInstance);
    inst.rebuild_at_rate(sample_rate);
    true
}

unsafe extern "C" fn plugin_deactivate(_plugin: *const ClapPlugin) {}
unsafe extern "C" fn plugin_start_processing(_plugin: *const ClapPlugin) -> bool {
    true
}
unsafe extern "C" fn plugin_stop_processing(_plugin: *const ClapPlugin) {}

unsafe extern "C" fn plugin_reset(plugin: *const ClapPlugin) {
    if plugin.is_null() || (*plugin).plugin_data.is_null() {
        return;
    }
    let inst = &mut *((*plugin).plugin_data as *mut PmsClapInstance);
    inst.suite.panic();
}

unsafe extern "C" fn plugin_process(
    plugin: *const ClapPlugin,
    process: *const ClapProcess,
) -> i32 {
    if plugin.is_null() || (*plugin).plugin_data.is_null() || process.is_null() {
        return CLAP_PROCESS_CONTINUE;
    }
    let p = &*process;
    if p.audio_outputs_count == 0 || p.audio_outputs.is_null() || p.frames_count == 0 {
        return CLAP_PROCESS_CONTINUE;
    }
    let out_buf = &*p.audio_outputs;
    if out_buf.data32.is_null() || out_buf.channel_count < 2 {
        return CLAP_PROCESS_CONTINUE;
    }

    let inst = &mut *((*plugin).plugin_data as *mut PmsClapInstance);
    let frames = p.frames_count as usize;
    let out_l = core::slice::from_raw_parts_mut(*out_buf.data32.add(0), frames);
    let out_r = core::slice::from_raw_parts_mut(*out_buf.data32.add(1), frames);

    let mut cursor = 0usize;
    if !p.in_events.is_null() {
        if let (Some(size_fn), Some(get_fn)) = ((*p.in_events).size, (*p.in_events).get) {
            let total = size_fn(p.in_events);
            for i in 0..total {
                let hdr = get_fn(p.in_events, i);
                if hdr.is_null() {
                    continue;
                }
                let ev_time = ((*hdr).time as usize).min(frames);
                if ev_time > cursor {
                    inst.suite.render(&mut out_l[cursor..ev_time], &mut out_r[cursor..ev_time]);
                    cursor = ev_time;
                }
                inst.dispatch_event(hdr);
            }
        }
    }

    if cursor < frames {
        inst.suite.render(&mut out_l[cursor..frames], &mut out_r[cursor..frames]);
    }

    CLAP_PROCESS_CONTINUE
}

unsafe extern "C" fn plugin_get_extension(
    _plugin: *const ClapPlugin,
    id: *const c_char,
) -> *const c_void {
    if id.is_null() {
        return ptr::null();
    }
    match CStr::from_ptr(id).to_bytes() {
        b"clap.audio-ports" => &AUDIO_PORTS_EXT as *const _ as *const c_void,
        b"clap.note-ports" => &NOTE_PORTS_EXT as *const _ as *const c_void,
        b"clap.params" => &PARAMS_EXT as *const _ as *const c_void,
        b"clap.state" => &STATE_EXT as *const _ as *const c_void,
        _ => ptr::null(),
    }
}

unsafe extern "C" fn plugin_on_main_thread(_plugin: *const ClapPlugin) {}

#[repr(transparent)]
struct SyncFeatures([*const c_char; 4]);
unsafe impl Sync for SyncFeatures {}

static FEATURES: SyncFeatures = SyncFeatures([
    b"instrument\0".as_ptr() as *const c_char,
    b"synthesizer\0".as_ptr() as *const c_char,
    b"stereo\0".as_ptr() as *const c_char,
    ptr::null(),
]);

static PLUGIN_DESC: ClapPluginDescriptor = ClapPluginDescriptor {
    clap_version: CLAP_VERSION,
    id: b"org.xirtus.pms.suite\0".as_ptr() as *const c_char,
    name: b"PMS Physical Modeling Suite\0".as_ptr() as *const c_char,
    vendor: b"Xirtus / PMS (SYMP / Moan / Sexos)\0".as_ptr() as *const c_char,
    url: b"https://github.com/xirtus/pms\0".as_ptr() as *const c_char,
    manual_url: b"https://xirtus.github.io/pms/\0".as_ptr() as *const c_char,
    support_url: b"https://github.com/xirtus/pms/issues\0".as_ptr() as *const c_char,
    version: b"0.1.0\0".as_ptr() as *const c_char,
    description: b"73 calibrated pure-Rust physical-modeling acoustic & electro-mechanical instruments\0"
        .as_ptr() as *const c_char,
    features: FEATURES.0.as_ptr(),
};

unsafe extern "C" fn factory_get_plugin_count(_factory: *const ClapPluginFactory) -> u32 {
    1
}

unsafe extern "C" fn factory_get_plugin_descriptor(
    _factory: *const ClapPluginFactory,
    index: u32,
) -> *const ClapPluginDescriptor {
    if index == 0 {
        &PLUGIN_DESC
    } else {
        ptr::null()
    }
}

unsafe extern "C" fn factory_create_plugin(
    _factory: *const ClapPluginFactory,
    _host: *const ClapHost,
    plugin_id: *const c_char,
) -> *const ClapPlugin {
    if plugin_id.is_null() {
        return ptr::null();
    }
    if CStr::from_ptr(plugin_id).to_bytes() != PLUGIN_ID_BYTES {
        return ptr::null();
    }

    let inst = Box::into_raw(Box::new(PmsClapInstance::new(48_000.0))) as *mut c_void;
    let plugin = Box::new(ClapPlugin {
        desc: &PLUGIN_DESC,
        plugin_data: inst,
        init: Some(plugin_init),
        destroy: Some(plugin_destroy),
        activate: Some(plugin_activate),
        deactivate: Some(plugin_deactivate),
        start_processing: Some(plugin_start_processing),
        stop_processing: Some(plugin_stop_processing),
        reset: Some(plugin_reset),
        process: Some(plugin_process),
        get_extension: Some(plugin_get_extension),
        on_main_thread: Some(plugin_on_main_thread),
    });
    Box::into_raw(plugin)
}

static PLUGIN_FACTORY: ClapPluginFactory = ClapPluginFactory {
    get_plugin_count: Some(factory_get_plugin_count),
    get_plugin_descriptor: Some(factory_get_plugin_descriptor),
    create_plugin: Some(factory_create_plugin),
};

unsafe extern "C" fn entry_init(_path: *const c_char) -> bool {
    true
}

unsafe extern "C" fn entry_deinit() {}

unsafe extern "C" fn entry_get_factory(factory_id: *const c_char) -> *const c_void {
    if factory_id.is_null() {
        return ptr::null();
    }
    if CStr::from_ptr(factory_id).to_bytes() == b"clap.plugin-factory" {
        &PLUGIN_FACTORY as *const _ as *const c_void
    } else {
        ptr::null()
    }
}

#[no_mangle]
pub static clap_entry: ClapPluginEntry = ClapPluginEntry {
    clap_version: CLAP_VERSION,
    init: Some(entry_init),
    deinit: Some(entry_deinit),
    get_factory: Some(entry_get_factory),
};

// ============================================================================
// Unit Tests
// ============================================================================

#[cfg(test)]
mod tests {
    use super::*;
    use std::vec::Vec;

    struct EventList {
        ptrs: Vec<*const ClapEventHeader>,
    }

    unsafe extern "C" fn ev_size(list: *const ClapInputEvents) -> u32 {
        let ctx = &*((*list).ctx as *const EventList);
        ctx.ptrs.len() as u32
    }

    unsafe extern "C" fn ev_get(list: *const ClapInputEvents, index: u32) -> *const ClapEventHeader {
        let ctx = &*((*list).ctx as *const EventList);
        ctx.ptrs[index as usize]
    }

    fn make_input_events(list: &mut EventList) -> ClapInputEvents {
        ClapInputEvents {
            ctx: list as *mut EventList as *mut c_void,
            size: Some(ev_size),
            get: Some(ev_get),
        }
    }

    unsafe fn render_block(
        plugin: *const ClapPlugin,
        in_events: *const ClapInputEvents,
        frames: usize,
    ) -> (Vec<f32>, Vec<f32>) {
        let mut l = std::vec![0.0_f32; frames];
        let mut r = std::vec![0.0_f32; frames];
        let mut ptrs = [l.as_mut_ptr(), r.as_mut_ptr()];
        let mut audio_out = ClapAudioBuffer {
            data32: ptrs.as_mut_ptr(),
            data64: ptr::null_mut(),
            channel_count: 2,
            latency: 0,
            constant_mask: 0,
        };
        let proc_ctx = ClapProcess {
            steady_time: 0,
            frames_count: frames as u32,
            transport: ptr::null(),
            audio_inputs: ptr::null(),
            audio_outputs: &mut audio_out,
            audio_inputs_count: 0,
            audio_outputs_count: 1,
            in_events,
            out_events: ptr::null(),
        };
        let status = ((*plugin).process.unwrap())(plugin, &proc_ctx);
        assert_eq!(status, CLAP_PROCESS_CONTINUE);
        (l, r)
    }

    #[test]
    fn clap_descriptor_instantiation_render_and_family_switching() {
        assert_eq!(CATALOG.len(), 107);
        unsafe {
            assert!((clap_entry.init.unwrap())(ptr::null()));

            let factory_ptr =
                (clap_entry.get_factory.unwrap())(b"clap.plugin-factory\0".as_ptr() as *const c_char);
            assert!(!factory_ptr.is_null());
            let factory = &*(factory_ptr as *const ClapPluginFactory);

            assert_eq!((factory.get_plugin_count.unwrap())(factory), 1);
            let desc = &*(factory.get_plugin_descriptor.unwrap())(factory, 0);
            assert_eq!(desc.clap_version, CLAP_VERSION);
            assert_eq!(CStr::from_ptr(desc.id).to_str().unwrap(), "org.xirtus.pms.suite");
            assert_eq!(
                CStr::from_ptr(desc.name).to_str().unwrap(),
                "PMS Physical Modeling Suite"
            );

            let plugin = (factory.create_plugin.unwrap())(
                factory,
                ptr::null(),
                b"org.xirtus.pms.suite\0".as_ptr() as *const c_char,
            );
            assert!(!plugin.is_null());
            assert!(((*plugin).init.unwrap())(plugin));
            assert!(((*plugin).activate.unwrap())(plugin, 48_000.0, 32, 4096));
            assert!(((*plugin).start_processing.unwrap())(plugin));

            // Verify extensions exist
            let params_ptr = ((*plugin).get_extension.unwrap())(
                plugin,
                b"clap.params\0".as_ptr() as *const c_char,
            );
            assert!(!params_ptr.is_null());
            let params = &*(params_ptr as *const ClapPluginParams);
            assert_eq!((params.count.unwrap())(plugin), PARAM_COUNT as u32);

            // Check Program parameter range covers all 107 instruments (0..=106)
            let mut pinfo = core::mem::zeroed::<ClapParamInfo>();
            assert!((params.get_info.unwrap())(plugin, PARAM_PROGRAM as u32, &mut pinfo));
            assert_eq!(pinfo.min_value, 0.0);
            assert_eq!(pinfo.max_value, 106.0);

            // Check 3-tier Virtual Player (0.75) & Expression Mode (Hybrid = 1.0) defaults
            let mut vp_val = -1.0_f64;
            assert!((params.get_value.unwrap())(plugin, PARAM_VIRTUAL_PLAYER as u32, &mut vp_val));
            assert!((vp_val - 0.75).abs() < 1e-9);
            let mut em_val = -1.0_f64;
            assert!((params.get_value.unwrap())(plugin, PARAM_EXPRESSION_MODE as u32, &mut em_val));
            assert!((em_val - 1.0).abs() < 1e-9);
            let mut em_buf = [0 as c_char; 32];
            assert!((params.value_to_text.unwrap())(
                plugin,
                PARAM_EXPRESSION_MODE as u32,
                em_val,
                em_buf.as_mut_ptr(),
                em_buf.len() as u32,
            ));
            assert_eq!(CStr::from_ptr(em_buf.as_ptr()).to_str().unwrap(), "Hybrid");

            // Test switching across distinct instrument families and rendering audible stereo output:
            //   0 = Solo Violin (strings)
            //   8 = Bb Trumpet (brass)
            //  23 = Bb Clarinet (reeds)
            //  34 = Concert Flute (flutes)
            //  50 = Concert Grand (pianos)
            //  56 = Studio Maple Kit (drums)
            //  65 = Tonewheel Organ (organs)
            //  67 = Rosewood Marimba (mallets)
            let test_cases: &[(usize, i16)] = &[
                (0, 69),
                (8, 65),
                (23, 60),
                (34, 72),
                (50, 60),
                (56, 38),
                (65, 60),
                (67, 64),
            ];

            for &(prog_idx, midi_key) in test_cases {
                let param_ev = ClapEventParamValue {
                    header: ClapEventHeader {
                        size: core::mem::size_of::<ClapEventParamValue>() as u32,
                        time: 0,
                        space_id: 0,
                        event_type: CLAP_EVENT_PARAM_VALUE,
                        flags: 0,
                    },
                    param_id: PARAM_PROGRAM as u32,
                    cookie: ptr::null_mut(),
                    note_id: -1,
                    port_index: 0,
                    channel: 0,
                    key: -1,
                    value: prog_idx as f64,
                };
                let note_on = ClapEventNote {
                    header: ClapEventHeader {
                        size: core::mem::size_of::<ClapEventNote>() as u32,
                        time: 16,
                        space_id: 0,
                        event_type: CLAP_EVENT_NOTE_ON,
                        flags: 0,
                    },
                    note_id: 1,
                    port_index: 0,
                    channel: 0,
                    key: midi_key,
                    velocity: 0.85,
                };
                let mut ev_list = EventList {
                    ptrs: std::vec![
                        &param_ev.header as *const ClapEventHeader,
                        &note_on.header as *const ClapEventHeader,
                    ],
                };
                let in_ev = make_input_events(&mut ev_list);
                let (l, r) = render_block(plugin, &in_ev, 9600);

                assert!(
                    l.iter().chain(&r).all(|x| x.is_finite()),
                    "NaN/Inf in program {} ({})",
                    prog_idx,
                    CATALOG[prog_idx].id
                );
                let peak = l
                    .iter()
                    .chain(&r)
                    .map(|x| x.abs())
                    .fold(0.0_f32, f32::max);
                assert!(
                    peak > 0.005 && peak <= 1.0,
                    "Program {} ({}) peak out of range: {}",
                    prog_idx,
                    CATALOG[prog_idx].id,
                    peak
                );

                // Verify Note Off with release velocity works cleanly
                let note_off = ClapEventNote {
                    header: ClapEventHeader {
                        size: core::mem::size_of::<ClapEventNote>() as u32,
                        time: 0,
                        space_id: 0,
                        event_type: CLAP_EVENT_NOTE_OFF,
                        flags: 0,
                    },
                    note_id: 1,
                    port_index: 0,
                    channel: 0,
                    key: midi_key,
                    velocity: 0.5,
                };
                let mut off_list = EventList {
                    ptrs: std::vec![&note_off.header as *const ClapEventHeader],
                };
                let off_ev = make_input_events(&mut off_list);
                let _ = render_block(plugin, &off_ev, 256);

                // Verify parameter readback matches program
                let mut cur_val = -1.0_f64;
                assert!((params.get_value.unwrap())(plugin, PARAM_PROGRAM as u32, &mut cur_val));
                assert_eq!(cur_val as usize, prog_idx);
            }

            // Test MIDI Program Change (0xC0) switches instrument and updates parameter cache
            let midi_pc = ClapEventMidi {
                header: ClapEventHeader {
                    size: core::mem::size_of::<ClapEventMidi>() as u32,
                    time: 0,
                    space_id: 0,
                    event_type: CLAP_EVENT_MIDI,
                    flags: 0,
                },
                port_index: 0,
                data: [0xC0, 48, 0], // Classical Guitar
            };
            let mut pc_list = EventList {
                ptrs: std::vec![&midi_pc.header as *const ClapEventHeader],
            };
            let pc_ev = make_input_events(&mut pc_list);
            let _ = render_block(plugin, &pc_ev, 64);
            let mut pc_val = -1.0_f64;
            assert!((params.get_value.unwrap())(plugin, PARAM_PROGRAM as u32, &mut pc_val));
            assert_eq!(pc_val as usize, 48);

            ((*plugin).stop_processing.unwrap())(plugin);
            ((*plugin).deactivate.unwrap())(plugin);
            ((*plugin).destroy.unwrap())(plugin);
            (clap_entry.deinit.unwrap())();
        }
    }
}
