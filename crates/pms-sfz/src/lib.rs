//! SFZ instruments for the PMS CC0 re-fit.
//!
//! The PMS plan re-fits its body, voicing and drum-mode tables to CC0 recordings (VCSL,
//! VSCO 2 CE, Karoryfer, Upright Piano KW), and those sets ship as SFZ. This crate loads an
//! SFZ instrument the way the reference engine, sfizz, reads it, so the reference notes a fit
//! compares against are exactly the notes a player would hear:
//!
//! - comments, `#define $VAR`, `#include` (kept inside the instrument folder),
//! - `<control>` (`default_path`, `note_offset`, `octave_offset`), `<global>`, `<master>`,
//!   `<group>`, `<region>` inheritance; values that run to the next opcode, so paths with
//!   spaces work; note names (`c#4` = 61),
//! - key and velocity ranges, `lorand`/`hirand`, `seq_length`/`seq_position` round robins,
//!   `trigger` (attack, release, first, legato), keyswitches (`sw_lokey`, `sw_hikey`,
//!   `sw_last`, `sw_default`), `group`/`off_by` choke,
//! - gain: `volume`, `pan`, `amp_veltrack`, `amp_velcurve_N`, `amp_keytrack`, key and velocity
//!   crossfades (`xfin_*`, `xfout_*`, `xf_velcurve`, `xf_keycurve`) with sfizz's formulas,
//! - pitch: `pitch_keycenter`, `pitch_keytrack`, `tune`/`pitch`, `transpose`,
//! - playback: `offset`, `end`, `loop_mode`, `loop_start`/`loop_end` (or the WAV `smpl` loop),
//!   the `ampeg_*` DAHDSR envelope.
//!
//! [`Sampler::render_note`] renders one reference note offline; nothing here plays audio.
//! Samples decode from WAV (16/24/32-bit PCM, 32/64-bit float) and FLAC.
//!
//! Credits: semantics follow sfizz (BSD-2-Clause, <https://github.com/sfztools/sfizz>); this is
//! an independent Rust implementation, not a translation of its code.

pub mod audio;
pub mod parse;

use std::collections::HashMap;
use std::fmt;
use std::path::{Path, PathBuf};
use std::sync::Arc;

pub use audio::SampleData;

#[derive(Debug, Clone)]
pub enum Error {
    Io(String, String),
    Parse(String),
    Path(String),
    Audio(String, String),
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Error::Io(p, e) => write!(f, "{p}: {e}"),
            Error::Parse(e) => write!(f, "SFZ parse error: {e}"),
            Error::Path(p) => write!(f, "sample path leaves the instrument folder: {p}"),
            Error::Audio(p, e) => write!(f, "{p}: {e}"),
        }
    }
}

impl std::error::Error for Error {}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Trigger {
    Attack,
    Release,
    First,
    Legato,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LoopMode {
    NoLoop,
    OneShot,
    Continuous,
    Sustain,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum XfCurve {
    Gain,
    Power,
}

/// `ampeg_*` envelope, times in seconds, sustain 0..1.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Envelope {
    pub delay: f32,
    pub attack: f32,
    pub hold: f32,
    pub decay: f32,
    pub sustain: f32,
    pub release: f32,
}

impl Default for Envelope {
    fn default() -> Self {
        // sfizz defaults: instant attack, full sustain, 1 ms release.
        Self { delay: 0.0, attack: 0.0, hold: 0.0, decay: 0.0, sustain: 1.0, release: 0.001 }
    }
}

/// One playable region, typed.
#[derive(Debug, Clone)]
pub struct Region {
    pub sample: PathBuf,
    /// The sample name as written (`*sine`, `*silence` and similar generators keep their `*`).
    pub sample_name: String,
    pub lokey: u8,
    pub hikey: u8,
    pub lovel: u8,
    pub hivel: u8,
    pub lorand: f32,
    pub hirand: f32,
    pub seq_length: u32,
    pub seq_position: u32,
    pub trigger: Trigger,
    pub sw_lokey: Option<u8>,
    pub sw_hikey: Option<u8>,
    pub sw_last: Option<u8>,
    pub sw_default: Option<u8>,
    pub group: i64,
    pub off_by: Option<i64>,
    pub pitch_keycenter: i32,
    pub pitch_keytrack: f32,
    pub tune_cents: f32,
    pub transpose: i32,
    pub volume_db: f32,
    pub pan: f32,
    pub amp_veltrack: f32,
    pub amp_velcurve: Vec<(u8, f32)>,
    pub amp_keytrack: f32,
    pub amp_keycenter: i32,
    pub xfin_key: Option<(u8, u8)>,
    pub xfout_key: Option<(u8, u8)>,
    pub xfin_vel: Option<(u8, u8)>,
    pub xfout_vel: Option<(u8, u8)>,
    pub xf_keycurve: XfCurve,
    pub xf_velcurve: XfCurve,
    pub offset: u64,
    pub end: Option<u64>,
    pub loop_mode: Option<LoopMode>,
    pub loop_start: Option<u64>,
    pub loop_end: Option<u64>,
    pub ampeg: Envelope,
}

fn f(op: &HashMap<String, String>, k: &str) -> Option<f32> {
    op.get(k).and_then(|v| v.trim().parse::<f32>().ok())
}
fn i(op: &HashMap<String, String>, k: &str) -> Option<i64> {
    op.get(k).and_then(|v| v.trim().parse::<f64>().ok()).map(|v| v as i64)
}
fn key(op: &HashMap<String, String>, k: &str, shift: i32) -> Option<u8> {
    op.get(k)
        .and_then(|v| parse::note(v))
        .map(|n| (n + shift).clamp(0, 127) as u8)
}
fn vel(op: &HashMap<String, String>, k: &str) -> Option<u8> {
    i(op, k).map(|v| v.clamp(0, 127) as u8)
}
fn range(op: &HashMap<String, String>, lo: &str, hi: &str, shift: i32, is_key: bool) -> Option<(u8, u8)> {
    let get = |k| if is_key { key(op, k, shift) } else { vel(op, k) };
    match (get(lo), get(hi)) {
        (None, None) => None,
        (a, b) => Some((a.unwrap_or(0), b.unwrap_or(127))),
    }
}
fn curve(op: &HashMap<String, String>, k: &str) -> XfCurve {
    match op.get(k).map(|s| s.trim()) {
        Some("gain") => XfCurve::Gain,
        _ => XfCurve::Power,
    }
}

impl Region {
    fn from_raw(raw: &parse::RawRegion, root: &Path) -> Result<Option<Self>, Error> {
        let op = &raw.opcodes;
        let Some(sample_name) = op.get("sample").cloned() else {
            return Ok(None);
        };
        let shift = raw.note_offset + 12 * raw.octave_offset;
        let sample = if sample_name.starts_with('*') {
            PathBuf::from(&sample_name)
        } else {
            parse::safe_join(root, &format!("{}{}", raw.default_path, sample_name))?
        };

        let (mut lokey, mut hikey) = (key(op, "lokey", shift).unwrap_or(0), key(op, "hikey", shift).unwrap_or(127));
        let key_op = key(op, "key", shift);
        if let Some(k) = key_op {
            lokey = k;
            hikey = k;
        }
        let pitch_keycenter = match op.get("pitch_keycenter").map(|s| s.trim()) {
            Some("sample") => 60,
            Some(v) => parse::note(v).map(|n| n + shift).unwrap_or(60),
            None => key_op.map(|k| k as i32).unwrap_or(60),
        };
        let trigger = match op.get("trigger").map(|s| s.trim()) {
            Some("release") | Some("release_key") => Trigger::Release,
            Some("first") => Trigger::First,
            Some("legato") => Trigger::Legato,
            _ => Trigger::Attack,
        };
        let loop_mode = op.get("loop_mode").or_else(|| op.get("loopmode")).map(|m| match m.trim() {
            "one_shot" => LoopMode::OneShot,
            "loop_continuous" => LoopMode::Continuous,
            "loop_sustain" => LoopMode::Sustain,
            _ => LoopMode::NoLoop,
        });
        let mut velcurve: Vec<(u8, f32)> = op
            .iter()
            .filter_map(|(k, v)| {
                let n = k.strip_prefix("amp_velcurve_")?.parse::<u8>().ok()?;
                Some((n.min(127), v.trim().parse::<f32>().ok()?.clamp(0.0, 1.0)))
            })
            .collect();
        velcurve.sort_by_key(|p| p.0);

        let ampeg = Envelope {
            delay: f(op, "ampeg_delay").unwrap_or(0.0).max(0.0),
            attack: f(op, "ampeg_attack").unwrap_or(0.0).max(0.0),
            hold: f(op, "ampeg_hold").unwrap_or(0.0).max(0.0),
            decay: f(op, "ampeg_decay").unwrap_or(0.0).max(0.0),
            sustain: (f(op, "ampeg_sustain").unwrap_or(100.0) / 100.0).clamp(0.0, 1.0),
            release: f(op, "ampeg_release").unwrap_or(0.001).max(0.0),
        };

        Ok(Some(Region {
            sample,
            sample_name,
            lokey,
            hikey,
            lovel: vel(op, "lovel").unwrap_or(1),
            hivel: vel(op, "hivel").unwrap_or(127),
            lorand: f(op, "lorand").unwrap_or(0.0),
            hirand: f(op, "hirand").unwrap_or(1.0),
            seq_length: i(op, "seq_length").unwrap_or(1).max(1) as u32,
            seq_position: i(op, "seq_position").unwrap_or(1).max(1) as u32,
            trigger,
            sw_lokey: key(op, "sw_lokey", shift),
            sw_hikey: key(op, "sw_hikey", shift),
            sw_last: key(op, "sw_last", shift),
            sw_default: key(op, "sw_default", shift),
            group: i(op, "group").unwrap_or(0),
            off_by: i(op, "off_by"),
            pitch_keycenter,
            pitch_keytrack: f(op, "pitch_keytrack").unwrap_or(100.0),
            tune_cents: f(op, "tune").or_else(|| f(op, "pitch")).unwrap_or(0.0),
            transpose: i(op, "transpose").unwrap_or(0) as i32,
            volume_db: f(op, "volume").unwrap_or(0.0),
            pan: (f(op, "pan").unwrap_or(0.0) / 100.0).clamp(-1.0, 1.0),
            amp_veltrack: f(op, "amp_veltrack").unwrap_or(100.0) / 100.0,
            amp_velcurve: velcurve,
            amp_keytrack: f(op, "amp_keytrack").unwrap_or(0.0),
            amp_keycenter: op.get("amp_keycenter").and_then(|v| parse::note(v)).unwrap_or(60),
            xfin_key: range(op, "xfin_lokey", "xfin_hikey", shift, true),
            xfout_key: range(op, "xfout_lokey", "xfout_hikey", shift, true),
            xfin_vel: range(op, "xfin_lovel", "xfin_hivel", 0, false),
            xfout_vel: range(op, "xfout_lovel", "xfout_hivel", 0, false),
            xf_keycurve: curve(op, "xf_keycurve"),
            xf_velcurve: curve(op, "xf_velcurve"),
            offset: i(op, "offset").unwrap_or(0).max(0) as u64,
            end: i(op, "end").map(|v| v.max(0) as u64),
            loop_mode,
            loop_start: i(op, "loop_start").or_else(|| i(op, "loopstart")).map(|v| v.max(0) as u64),
            loop_end: i(op, "loop_end").or_else(|| i(op, "loopend")).map(|v| v.max(0) as u64),
            ampeg,
        }))
    }

    pub fn has_key(&self, key: u8) -> bool {
        key >= self.lokey && key <= self.hikey
    }

    pub fn has_vel(&self, v: u8) -> bool {
        v >= self.lovel && v <= self.hivel
    }

    /// Velocity gain, as sfizz computes it: the velocity curve (default `v^2`) scaled by
    /// `amp_veltrack`.
    pub fn velocity_gain(&self, velocity: u8) -> f32 {
        let v = velocity as f32 / 127.0;
        let g = if self.amp_velcurve.is_empty() {
            v * v
        } else {
            let mut pts = Vec::with_capacity(self.amp_velcurve.len() + 2);
            if self.amp_velcurve[0].0 > 0 {
                pts.push((0u8, 0.0f32));
            }
            pts.extend_from_slice(&self.amp_velcurve);
            if pts.last().map(|p| p.0) != Some(127) {
                pts.push((127, 1.0));
            }
            let x = velocity;
            let mut g = pts.last().map(|p| p.1).unwrap_or(1.0);
            for w in pts.windows(2) {
                if x >= w[0].0 && x <= w[1].0 {
                    let span = (w[1].0 - w[0].0).max(1) as f32;
                    g = w[0].1 + (w[1].1 - w[0].1) * (x - w[0].0) as f32 / span;
                    break;
                }
            }
            g
        };
        let t = self.amp_veltrack;
        let d = t.abs() * (1.0 - g);
        if t < 0.0 { d } else { 1.0 - d }
    }

    /// Every static gain for this key and velocity: volume, keytrack, velocity, crossfades.
    pub fn note_gain(&self, key: u8, velocity: u8) -> f32 {
        let mut g = db(self.volume_db);
        g *= db(self.amp_keytrack * (key as i32 - self.amp_keycenter) as f32);
        g *= self.velocity_gain(velocity);
        g *= xf_in(self.xfin_key, key, self.xf_keycurve) * xf_out(self.xfout_key, key, self.xf_keycurve);
        g *= xf_in(self.xfin_vel, velocity, self.xf_velcurve) * xf_out(self.xfout_vel, velocity, self.xf_velcurve);
        g
    }

    /// Playback-rate ratio for `key` (before the sample-rate ratio).
    pub fn pitch_ratio(&self, key: u8) -> f64 {
        let cents = self.pitch_keytrack as f64 * (key as i32 - self.pitch_keycenter) as f64
            + self.tune_cents as f64
            + 100.0 * self.transpose as f64;
        2f64.powf(cents / 1200.0)
    }
}

fn db(x: f32) -> f32 {
    10f32.powf(x / 20.0)
}

fn xf_in(r: Option<(u8, u8)>, x: u8, c: XfCurve) -> f32 {
    let Some((lo, hi)) = r else { return 1.0 };
    if x < lo {
        return 0.0;
    }
    if x >= hi {
        return 1.0;
    }
    let t = (x - lo) as f32 / (hi - lo) as f32;
    if c == XfCurve::Power { t.sqrt() } else { t }
}

fn xf_out(r: Option<(u8, u8)>, x: u8, c: XfCurve) -> f32 {
    let Some((lo, hi)) = r else { return 1.0 };
    if x <= lo {
        return 1.0;
    }
    if x > hi {
        return 0.0;
    }
    let t = (hi - x) as f32 / (hi - lo).max(1) as f32;
    if c == XfCurve::Power { t.sqrt() } else { t }
}

/// A loaded SFZ instrument.
#[derive(Debug, Clone)]
pub struct Instrument {
    pub root: PathBuf,
    pub regions: Vec<Region>,
}

impl Instrument {
    /// Loads an `.sfz` file. Samples are not read until [`Sampler::new`].
    pub fn load(path: &Path) -> Result<Self, Error> {
        let text = parse::read_expanded(path)?;
        let root = path.parent().unwrap_or(Path::new(".")).to_path_buf();
        Self::from_expanded(&text, root)
    }

    /// Parses SFZ text whose samples live under `root` (no `#include`).
    pub fn parse(text: &str, root: &Path) -> Result<Self, Error> {
        let text = parse::expand_text(text)?;
        Self::from_expanded(&text, root.to_path_buf())
    }

    fn from_expanded(text: &str, root: PathBuf) -> Result<Self, Error> {
        let mut regions = Vec::new();
        for raw in parse::regions(text)? {
            if let Some(r) = Region::from_raw(&raw, &root)? {
                regions.push(r);
            }
        }
        Ok(Self { root, regions })
    }

    /// Keys any region answers on.
    pub fn key_range(&self) -> Option<(u8, u8)> {
        let lo = self.regions.iter().filter(|r| r.trigger == Trigger::Attack).map(|r| r.lokey).min()?;
        let hi = self.regions.iter().filter(|r| r.trigger == Trigger::Attack).map(|r| r.hikey).max()?;
        Some((lo, hi))
    }
}

/// Selection state: round-robin counters, the last keyswitch, held keys.
#[derive(Debug, Clone, Default)]
pub struct PlayState {
    seq: HashMap<(u8, usize), u32>,
    pub last_switch: Option<u8>,
    pub held: Vec<u8>,
}

impl PlayState {
    pub fn new(inst: &Instrument) -> Self {
        let last_switch = inst.regions.iter().find_map(|r| r.sw_default);
        Self { last_switch, ..Default::default() }
    }

    /// Regions that sound for this event. `rand` is 0..1 (the `lorand`/`hirand` draw).
    pub fn select(&mut self, inst: &Instrument, key: u8, velocity: u8, rand: f32, trigger: Trigger) -> Vec<usize> {
        if trigger == Trigger::Attack {
            if let Some(r) = inst.regions.iter().find(|r| {
                matches!((r.sw_lokey, r.sw_hikey), (Some(lo), Some(hi)) if key >= lo && key <= hi)
            }) {
                if r.sw_last.is_some() {
                    self.last_switch = Some(key);
                }
            }
        }
        let first = self.held.is_empty();
        let mut hits = Vec::new();
        for (idx, r) in inst.regions.iter().enumerate() {
            if !r.has_key(key) || !r.has_vel(velocity) {
                continue;
            }
            let trig_ok = match (trigger, r.trigger) {
                (Trigger::Release, Trigger::Release) => true,
                (Trigger::Release, _) | (_, Trigger::Release) => false,
                (_, Trigger::Attack) => true,
                (_, Trigger::First) => first,
                (_, Trigger::Legato) => !first,
            };
            if !trig_ok {
                continue;
            }
            if let Some(sw) = r.sw_last {
                if self.last_switch != Some(sw) {
                    continue;
                }
            }
            if rand < r.lorand || (rand >= r.hirand && r.hirand < 1.0) {
                continue;
            }
            if r.seq_length > 1 {
                // sfizz counts per region; regions sharing key, velocity and length share a cycle.
                let c = self.seq.entry((key, idx)).or_insert(0);
                let pos = (*c % r.seq_length) + 1;
                *c += 1;
                if pos != r.seq_position {
                    continue;
                }
            }
            hits.push(idx);
        }
        match trigger {
            Trigger::Release => self.held.retain(|&k| k != key),
            _ => {
                if !self.held.contains(&key) {
                    self.held.push(key);
                }
            }
        }
        hits
    }
}

/// Renders reference notes offline from an instrument and its decoded samples.
pub struct Sampler {
    pub instrument: Instrument,
    samples: HashMap<PathBuf, Arc<SampleData>>,
    state: PlayState,
}

impl Sampler {
    /// Decodes every sample the instrument names. Missing files are an error.
    pub fn new(instrument: Instrument) -> Result<Self, Error> {
        let mut samples = HashMap::new();
        for r in &instrument.regions {
            if r.sample_name.starts_with('*') || samples.contains_key(&r.sample) {
                continue;
            }
            let data = audio::load(&r.sample)?;
            samples.insert(r.sample.clone(), Arc::new(data));
        }
        let state = PlayState::new(&instrument);
        Ok(Self { instrument, samples, state })
    }

    pub fn load(path: &Path) -> Result<Self, Error> {
        Self::new(Instrument::load(path)?)
    }

    /// Renders `key` at `velocity`, held for `hold` seconds and then released, at `fs`, for
    /// `total` seconds. Release-triggered regions start at the release. Linear interpolation;
    /// fits compare spectra and envelopes, so this is accurate enough and fully deterministic.
    pub fn render_note(&mut self, key: u8, velocity: u8, hold: f64, total: f64, fs: f64, rand: f32) -> (Vec<f32>, Vec<f32>) {
        let n = (total * fs).round().max(0.0) as usize;
        let rel_at = ((hold * fs).round() as usize).min(n);
        let mut l = vec![0.0f32; n];
        let mut r = vec![0.0f32; n];
        let inst = self.instrument.clone();
        let attack = self.state.select(&inst, key, velocity, rand, Trigger::Attack);
        let release = self.state.select(&inst, key, velocity, rand, Trigger::Release);
        for idx in attack {
            self.voice(&inst.regions[idx], key, velocity, 0, Some(rel_at), fs, &mut l, &mut r);
        }
        for idx in release {
            self.voice(&inst.regions[idx], key, velocity, rel_at, None, fs, &mut l, &mut r);
        }
        (l, r)
    }

    #[allow(clippy::too_many_arguments)]
    fn voice(&self, reg: &Region, key: u8, velocity: u8, start: usize, release_at: Option<usize>, fs: f64, l: &mut [f32], r: &mut [f32]) {
        let Some(data) = self.samples.get(&reg.sample) else { return };
        let frames = data.frames() as u64;
        let end = reg.end.map(|e| e.min(frames.saturating_sub(1))).unwrap_or(frames.saturating_sub(1)) as f64;
        let mode = reg.loop_mode.unwrap_or(if data.loop_points.is_some() || reg.loop_start.is_some() {
            LoopMode::Continuous
        } else {
            LoopMode::NoLoop
        });
        let (ls, le) = match (reg.loop_start, reg.loop_end, data.loop_points) {
            (Some(s), Some(e), _) => (s as f64, e as f64),
            (_, _, Some((s, e))) => (s as f64, e as f64),
            _ => (0.0, end),
        };
        let looping = matches!(mode, LoopMode::Continuous | LoopMode::Sustain) && le > ls + 1.0;
        let step = reg.pitch_ratio(key) * data.rate / fs;
        let gain = reg.note_gain(key, velocity);
        // Constant-power pan law, as sfizz.
        let p = (reg.pan + 1.0) * 0.25 * std::f32::consts::PI;
        let (pl, pr) = (p.cos() * std::f32::consts::SQRT_2, p.sin() * std::f32::consts::SQRT_2);
        let env = reg.ampeg;
        let one_shot = mode == LoopMode::OneShot;
        let mut pos = reg.offset as f64;
        let mut released_at: Option<usize> = None;
        let mut level_at_release = 0.0f32;
        for n in start..l.len() {
            if !one_shot && released_at.is_none() && release_at.is_some_and(|ra| n >= ra) {
                released_at = Some(n);
                level_at_release = env_level(&env, (n - start) as f32 / fs as f32);
            }
            let amp = match released_at {
                None => env_level(&env, (n - start) as f32 / fs as f32),
                Some(ra) => {
                    let t = (n - ra) as f32 / fs as f32;
                    if t >= env.release {
                        break;
                    }
                    level_at_release * (1.0 - t / env.release.max(1e-6))
                }
            };
            if looping && pos >= le && (mode == LoopMode::Continuous || released_at.is_none()) {
                pos = ls + (pos - le) % (le - ls);
            }
            if pos >= end {
                break;
            }
            let i0 = pos as usize;
            let fr = (pos - i0 as f64) as f32;
            let (a0, b0) = data.frame(i0);
            let (a1, b1) = data.frame(i0 + 1);
            let sl = a0 + (a1 - a0) * fr;
            let sr = b0 + (b1 - b0) * fr;
            let g = gain * amp;
            l[n] += sl * g * pl;
            r[n] += sr * g * pr;
            pos += step;
        }
    }
}

/// Linear-segment DAHDS level at time `t` after note-on.
fn env_level(e: &Envelope, t: f32) -> f32 {
    let mut t = t - e.delay;
    if t < 0.0 {
        return 0.0;
    }
    if t < e.attack {
        return t / e.attack;
    }
    t -= e.attack;
    if t < e.hold {
        return 1.0;
    }
    t -= e.hold;
    if t < e.decay {
        return 1.0 - (1.0 - e.sustain) * t / e.decay;
    }
    e.sustain
}
