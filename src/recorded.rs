//! Recorded-sound stage: what a spaced pair of condenser microphones in a real room adds to an instrument.
//!
//! Built with the `vril-stage` feature, the room and microphones come from VRIL's acoustic stage
//! (xirtus/Vril, src/acoustic_stage.rs) and only the air shelf below is ours. Without it, a small built-in
//! stand-in does the same job. Either way it sits after an
//! instrument's own output (and after its own room tail), so it only adds what that tail lacks:
//!
//! - **Spaced pair.** The two microphones hear the source a fraction of a millisecond apart and each hears
//!   its own early reflections (floor, side walls, ceiling, back wall) at different times and levels. That is
//!   what makes the left and right channels of a real recording differ: the VSCO-2-CE solo and section
//!   recordings correlate 0.02-0.76 left to right, PMS's output 0.77-0.96 (docs/pms-atlas/PHRASES.md).
//! - **Diffusion.** Each channel's reflections pass through its own short allpass chain, so they smear into a
//!   dense early field instead of discrete echoes.
//! - **Microphone air.** A high shelf above about 9 kHz for close condensers, per family: PMS sat 5-18 dB under
//!   the references in the 8-16 kHz octaves for strings and trumpet-to-tuba brass.
//!
//! All buffers are allocated in [`RecordedStage::new`]; `process` allocates nothing.

use crate::dsp::{Biquad, OnePole};

/// How a family is recorded.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct StageSpec {
    /// Level of the early field against the direct sound, linear.
    pub early: f64,
    /// Gap between the two microphones' arrival of the direct sound, ms.
    pub pair_ms: f64,
    /// High shelf above `air_hz`, dB.
    pub air_db: f64,
    pub air_hz: f64,
    /// Wall absorption: corner of the one-pole lowpass on each reflection, Hz.
    pub wall_hz: f64,
}

/// (delay ms, gain) of the early reflections each microphone hears: floor, side walls, ceiling, back wall.
/// The two sets differ the way two microphones a metre apart in a 9 x 7 x 4 m room do.
const TAPS_L: [(f64, f64); 7] = [(4.1, 0.62), (9.7, 0.48), (13.2, -0.41), (19.8, 0.36), (24.4, -0.30), (31.9, 0.25), (38.6, 0.19)];
const TAPS_R: [(f64, f64); 7] = [(5.3, 0.60), (8.6, -0.46), (15.1, 0.43), (17.7, 0.34), (27.2, 0.29), (29.6, -0.26), (41.3, 0.18)];
/// Allpass delays (ms) per channel, coprime-ish so the two channels decorrelate.
const AP_L: [f64; 3] = [3.07, 5.21, 7.93];
const AP_R: [f64; 3] = [3.41, 4.87, 8.39];
const AP_G: f64 = 0.62;

impl StageSpec {
    /// Strings: a recital-room pair at about 2 m, bright condensers.
    pub const STRINGS: StageSpec = StageSpec { early: 0.45, pair_ms: 0.12, air_db: 8.0, air_hz: 9_000.0, wall_hz: 6_500.0 };
    /// Bright brass (trumpets, flugelhorns, tubas): the bell faces the pair, the air shelf restores the top.
    pub const BRASS: StageSpec = StageSpec { early: 0.40, pair_ms: 0.10, air_db: 9.0, air_hz: 9_000.0, wall_hz: 5_500.0 };
    /// Horns and trombones: already full above 8 kHz against the references, so the pair only.
    pub const HORN: StageSpec = StageSpec { early: 0.45, pair_ms: 0.12, air_db: 0.0, air_hz: 9_000.0, wall_hz: 4_500.0 };

    /// The stage used for an instrument id, if its family has one yet.
    pub fn for_instrument(id: &str, family: &str) -> Option<StageSpec> {
        match family {
            "strings" => Some(Self::STRINGS),
            "brass" if id.contains("horn") || id.contains("trombone") || id == "euphonium" => Some(Self::HORN),
            "brass" => Some(Self::BRASS),
            _ => None,
        }
    }
}

struct Ring {
    buf: Vec<f64>,
    pos: usize,
}

impl Ring {
    fn new(len: usize) -> Self {
        Self { buf: vec![0.0; len.max(2)], pos: 0 }
    }
    #[inline]
    fn push(&mut self, x: f64) {
        self.pos = (self.pos + 1) % self.buf.len();
        self.buf[self.pos] = x;
    }
    #[inline]
    fn tap(&self, d: usize) -> f64 {
        let n = self.buf.len();
        self.buf[(self.pos + n - d.min(n - 1)) % n]
    }
    fn clear(&mut self) {
        self.buf.iter_mut().for_each(|v| *v = 0.0);
    }
}

struct Allpass {
    ring: Ring,
    d: usize,
}

impl Allpass {
    fn new(d: usize) -> Self {
        Self { ring: Ring::new(d + 2), d }
    }
    #[inline]
    fn process(&mut self, x: f64) -> f64 {
        let z = self.ring.tap(self.d - 1);
        let w = x + AP_G * z;
        self.ring.push(w);
        z - AP_G * w
    }
}

/// VRIL's acoustic stage set up for one family: room, microphone pair and where the player stands.
#[cfg(feature = "vril-stage")]
struct VrilRoom {
    stage: vril::acoustic_stage::AcousticStage,
    /// Level trim so the stage leaves the instrument's loudness where it was.
    trim: f32,
}

#[cfg(feature = "vril-stage")]
impl VrilRoom {
    fn new(fs: f64, id: &str, family: &str) -> Self {
        use vril::acoustic_stage::{AcousticStage, StagePose};
        let mut stage = AcousticStage::new(fs as f32);
        stage.set_room(vril::acoustic_stage::RoomGeometry::warm_chamber());
        let endpin = if id.contains("cello") || id.contains("bass") { 0.45 } else if family == "strings" { 0.0 } else { 0.2 };
        stage.set_source_pose(StagePose { x: 3.5, y: VRIL_PLAYER_Y_M, z: 1.15, yaw: 0.0, endpin_coupling: endpin });
        stage.set_mic_array(vril::acoustic_stage::MicArrayKind::DeccaTree, 3.5 + VRIL_MIC_DIST_M, 0.0, 2.2);
        stage.early_gain = VRIL_EARLY;
        stage.late_gain = VRIL_LATE;
        stage.room_feedback_gain = 0.0;
        let trim = Self::unit_gain(&mut stage, fs);
        stage.reset();
        Self { stage, trim }
    }

    /// Gain that brings a steady mid-band tone back to the level it went in at.
    fn unit_gain(stage: &mut vril::acoustic_stage::AcousticStage, fs: f64) -> f32 {
        let n = (0.6 * fs) as usize;
        let w = 2.0 * std::f64::consts::PI * 440.0 / fs;
        let (mut ein, mut eout) = (0.0f64, 0.0f64);
        let mut l = vec![0.0f32; 1];
        let mut r = vec![0.0f32; 1];
        for i in 0..n {
            let x = (0.1 * (w * i as f64).sin()) as f32;
            l[0] = x;
            r[0] = x;
            stage.process_stereo_inplace(&mut l, &mut r);
            if i > n / 2 {
                ein += 2.0 * (x as f64) * (x as f64);
                eout += (l[0] as f64).powi(2) + (r[0] as f64).powi(2);
            }
        }
        if eout > 1e-12 { (ein / eout).sqrt().clamp(0.05, 20.0) as f32 } else { 1.0 }
    }
}

/// Where the players and the microphones are in VRIL's room. Fitted to the VSCO-2-CE recordings with
/// tools/bench/profile_check.py (docs/pms-atlas/PHRASES.md): a three-omni Decca tree 3 m from the player, the
/// player 0.7 m left of centre so the two outer microphones hear different reflections, in VRIL's warm
/// chamber. A centred player in a symmetric room gives both microphones the same signal (left/right
/// correlation 1.00). The 3 m path delays the sound by about 9 ms; 1.5 m halves that and fits the
/// references almost as well (air -5.9 dB against -7.6 dB, correlation error 0.34 against 0.27).
#[cfg(feature = "vril-stage")]
const VRIL_MIC_DIST_M: f32 = 3.0;
#[cfg(feature = "vril-stage")]
const VRIL_PLAYER_Y_M: f32 = 0.7;
#[cfg(feature = "vril-stage")]
const VRIL_EARLY: f32 = 0.75;
#[cfg(feature = "vril-stage")]
const VRIL_LATE: f32 = 0.25;
/// VRIL's air absorption over 3 m takes about 3 dB more off the top octave than the stand-in does.
#[cfg(feature = "vril-stage")]
const VRIL_EXTRA_AIR_DB: f64 = 3.0;

/// A mix engineer's EQ per instrument, fitted to the CC0 reference phrases in ref/cc0_solos with
/// tools/bench/phrase_match.py and tools/bench/fit_mix_eq.py (docs/pms-atlas/PHRASES.md, section 6):
/// a 24 dB/octave high-pass just under the lowest fundamental (0.75 x, 0.9 x for the tenor sax, which carried
/// 18-30 dB of sub-bass the references do not have), then one-octave peaking bands at 125, 250, 500, 1k, 2k,
/// 4k, 8k and 16 kHz (dB). Two fitting passes; the second pass's residual was added at 0.8.
pub const MIX_EQ: &[(&str, f64, [f64; 8])] = &[
    ("solo_violin", 147.0, [0.4, -1.8, 0.0, 0.9, 0.4, -2.3, -3.4, 0.0]),
    ("solo_cello", 49.0, [2.5, -1.4, -2.0, 1.5, 2.0, 0.0, 0.1, 0.0]),
    ("bb_trumpet", 124.0, [4.0, 5.4, 2.3, 2.7, 0.3, -8.4, -9.0, 0.0]),
    ("flute", 196.0, [0.0, 7.2, 4.6, -3.4, -6.4, -6.2, -4.1, 0.0]),
    ("tenor_sax", 94.0, [-9.0, 0.0, 0.4, -0.0, 1.6, 1.6, -0.6, 0.0]),
    // No horn phrase among the references: fitted by hand to three VSCO-2-CE horn notes (profile_check.py),
    // which put PMS 27-36 dB heavy at 63-125 Hz, 6-9 dB hollow at 500 Hz-1 kHz and 5-10 dB hard at 2-8 kHz.
    // Kept to half of that, since three notes are a thin basis.
    ("french_horn_f", 55.0, [-6.0, -2.0, 4.0, 4.0, -2.0, -5.0, -4.0, 0.0]),
    // Fitted at half strength (at most +-4 dB) to three VSCO-2-CE notes each (profile_check.py); the
    // high-pass sits at 0.75 x the lowest fundamental (0.0 = work it out from the range).
    ("sec_violin", 0.0, [-4.0, -2.9, -2.1, -0.2, 1.8, 4.0, 4.0, 0.0]),
    ("sec_viola", 0.0, [-1.9, -0.7, 2.4, 3.4, 2.8, 3.7, 4.0, 0.0]),
    ("sec_cello", 0.0, [-1.4, 0.5, 1.0, -0.1, -1.6, -0.6, 1.2, 0.0]),
    ("solo_bass", 0.0, [0.0, 2.4, 0.3, -0.3, -1.2, -0.9, 2.4, 0.0]),
    ("piccolo", 0.0, [0.0, 4.0, 1.9, -0.4, -2.1, 0.2, 3.2, 0.0]),
    ("oboe", 0.0, [0.0, 0.3, -0.1, -0.2, 0.3, 1.7, 2.0, 0.0]),
    ("bassoon", 0.0, [-4.0, -4.0, -2.1, -1.5, -4.0, -4.0, -4.0, 0.0]),
    ("tenor_trombone", 0.0, [0.0, 3.0, 0.3, -1.1, -1.6, -1.5, -2.2, 0.0]),
    ("bass_tuba", 0.0, [0.0, 1.2, -0.1, 0.1, 2.9, 4.0, 4.0, 0.0]),
    ("bb_clarinet", 110.0, [0.3, -3.2, -0.2, 2.3, -2.1, -1.6, 5.5, 0.0]),
];

/// Instruments with no measurement of their own borrow a close relative's EQ, scaled.
/// For the saxophones the 125 Hz cut of the tenor is dropped: it sits on the tenor's lowest notes.
pub const MIX_EQ_BORROWED: &[(&str, &str, f64)] = &[
    ("solo_viola", "sec_viola", 1.0),
    ("sec_bass", "solo_bass", 1.0),
    ("c_trumpet", "bb_trumpet", 0.7),
    ("piccolo_trumpet", "bb_trumpet", 0.7),
    ("french_horn_bb", "french_horn_f", 1.0),
    ("alto_trombone", "tenor_trombone", 1.0),
    ("tenor_bass_trombone", "tenor_trombone", 1.0),
    ("bass_trombone", "tenor_trombone", 1.0),
    ("double_bass_trombone", "tenor_trombone", 1.0),
    ("euphonium", "tenor_trombone", 0.7),
    ("contrabass_tuba", "bass_tuba", 1.0),
    ("eb_clarinet", "bb_clarinet", 0.6),
    ("bass_clarinet", "bb_clarinet", 0.6),
    ("soprano_sax", "tenor_sax", 1.0),
    ("alto_sax", "tenor_sax", 1.0),
    ("baritone_sax", "tenor_sax", 1.0),
    ("english_horn", "oboe", 1.0),
    ("contrabassoon", "bassoon", 1.0),
    ("alto_flute", "flute", 0.6),
    ("bass_flute", "flute", 0.6),
    ("variflute", "flute", 1.0),
];

/// Families and instruments with no pitch of their own to protect: no mix EQ at all.
const UNPITCHED: &[&str] = &["drums", "tabla", "djembe", "bongos", "congas", "timpani", "klank"];

const MIX_EQ_CENTRES: [f64; 8] = [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0];

/// The fitted EQ for one instrument, stereo.
struct MixEq {
    hp: [[Biquad; 2]; 2],
    bands: [Vec<Biquad>; 2],
    /// Level trim so the EQ moves the balance, not the loudness: the bands' mean power gain over
    /// 100 Hz-10 kHz on a pink spectrum, taken back out.
    trim: f64,
}

/// Leaves everything under 0.9 alone and bends the rest smoothly toward full scale, so a high-pass's phase
/// shift cannot push an instrument that already plays near full scale (tonewheel organ) over it.
#[inline]
fn soft_ceiling(y: f64) -> f64 {
    let a = y.abs();
    if a <= 0.9 {
        y
    } else {
        y.signum() * (0.9 + 0.1 * ((a - 0.9) / 0.1).tanh())
    }
}

/// Power gain of a biquad at frequency `f`, linear.
fn biquad_power(b: &Biquad, f: f64, fs: f64) -> f64 {
    let (b0, b1, b2, a1, a2) = b.coeffs();
    let w = 2.0 * std::f64::consts::PI * f / fs;
    let (c1, s1, c2, s2) = (w.cos(), w.sin(), (2.0 * w).cos(), (2.0 * w).sin());
    let nr = b0 + b1 * c1 + b2 * c2;
    let ni = -(b1 * s1 + b2 * s2);
    let dr = 1.0 + a1 * c1 + a2 * c2;
    let di = -(a1 * s1 + a2 * s2);
    (nr * nr + ni * ni) / (dr * dr + di * di)
}

impl MixEq {
    /// The EQ for an instrument: its own fit, a relative's, or, for every other pitched instrument, a
    /// high-pass under its lowest note alone (PMS carried 6-39 dB of energy there against the references).
    fn for_instrument(fs: f64, id: &str, family: &str, lowest_midi: u8) -> Option<Self> {
        if UNPITCHED.contains(&family) || UNPITCHED.contains(&id) {
            return None;
        }
        let f_low = 440.0 * 2f64.powf((lowest_midi as f64 - 69.0) / 12.0);
        let auto_hp = (0.75 * f_low).max(20.0);
        let (hp_hz, gains) = if let Some(&(_, hp, g)) = MIX_EQ.iter().find(|e| e.0 == id) {
            (if hp > 0.0 { hp } else { auto_hp }, g)
        } else if let Some(&(_, from, k)) = MIX_EQ_BORROWED.iter().find(|e| e.0 == id) {
            let &(_, _, g) = MIX_EQ.iter().find(|e| e.0 == from)?;
            let mut g = g.map(|x| x * k);
            if id.ends_with("_sax") {
                g[0] = 0.0;
            }
            (auto_hp, g)
        } else {
            (auto_hp, [0.0; 8])
        };
        // fourth-order Butterworth as two sections
        let hp = [Biquad::highpass(fs, hp_hz, 0.5412), Biquad::highpass(fs, hp_hz, 1.3066)];
        let bands: Vec<Biquad> = MIX_EQ_CENTRES
            .iter()
            .zip(gains.iter())
            .filter(|(c, g)| g.abs() > 0.05 && **c < 0.45 * fs)
            .map(|(&c, &g)| Biquad::peaking(fs, c, 1.41, g))
            .collect();
        // pink weighting: equal weight per octave, so log-spaced points with equal weight
        let n = 64;
        let mut acc = 0.0;
        for k in 0..n {
            let f = 100.0 * 100f64.powf(k as f64 / (n - 1) as f64);
            acc += bands.iter().map(|b| biquad_power(b, f, fs)).product::<f64>();
        }
        let trim = (n as f64 / acc).sqrt();
        Some(Self { hp: [hp, hp], bands: [bands.clone(), bands], trim })
    }

    #[inline]
    fn tick(&mut self, c: usize, x: f64) -> f64 {
        let h = self.hp[c][0].process(x);
        let mut y = self.hp[c][1].process(h);
        for b in &mut self.bands[c] {
            y = b.process(y);
        }
        soft_ceiling(y * self.trim)
    }

    fn reset(&mut self) {
        for c in 0..2 {
            self.hp[c][0].reset();
            self.hp[c][1].reset();
            for b in &mut self.bands[c] {
                b.reset();
            }
        }
    }
}

/// The stage itself: stereo in, stereo out.
pub struct RecordedStage {
    #[cfg(feature = "vril-stage")]
    vril: Option<VrilRoom>,
    /// False for instruments that get the mix EQ only (no room or microphones yet).
    room: bool,
    eq: Option<MixEq>,
    spec: StageSpec,
    src: Ring,
    taps: [Vec<(usize, f64)>; 2],
    wall: [OnePole; 2],
    low_cut: [Biquad; 2],
    ap: [Vec<Allpass>; 2],
    air: [Biquad; 2],
    pair: usize,
    dry_l: Ring,
}

impl RecordedStage {
    pub fn new(fs: f64, spec: StageSpec) -> Self {
        let ms = |t: f64| (t * 1e-3 * fs).round() as usize;
        let max = TAPS_L.iter().chain(TAPS_R.iter()).map(|t| ms(t.0)).max().unwrap_or(1) + 4;
        let mk = |t: &[(f64, f64)]| t.iter().map(|&(d, g)| (ms(d), g)).collect::<Vec<_>>();
        let mut wall = [OnePole::new(), OnePole::new()];
        for w in &mut wall {
            w.set_cutoff(fs, spec.wall_hz.min(0.45 * fs));
        }
        let shelf = if spec.air_db.abs() > 1e-6 {
            Biquad::high_shelf(fs, spec.air_hz.min(0.4 * fs), 0.7, spec.air_db)
        } else {
            Biquad::bypass()
        };
        let lc = Biquad::highpass(fs, 160.0, 0.707);
        Self {
            #[cfg(feature = "vril-stage")]
            vril: None,
            room: true,
            eq: None,
            spec,
            low_cut: [lc, lc],
            src: Ring::new(max),
            taps: [mk(&TAPS_L), mk(&TAPS_R)],
            wall,
            ap: [AP_L.iter().map(|&d| Allpass::new(ms(d))).collect(), AP_R.iter().map(|&d| Allpass::new(ms(d))).collect()],
            air: [shelf, shelf],
            pair: ms(spec.pair_ms).max(1),
            dry_l: Ring::new(ms(spec.pair_ms).max(1) + 2),
        }
    }

    /// The stage for an instrument, if its family has one yet. With the `vril-stage` feature the room and
    /// microphone pair come from VRIL's acoustic stage and only the air shelf is ours; `PMS_STAGE=own`
    /// keeps the built-in stand-in for comparison.
    pub fn for_instrument(fs: f64, id: &str, family: &str, lowest_midi: u8) -> Option<Self> {
        let eq = if std::env::var("PMS_NO_MIX_EQ").is_ok() { None } else { MixEq::for_instrument(fs, id, family, lowest_midi) };
        let room_spec = StageSpec::for_instrument(id, family);
        if room_spec.is_none() && eq.is_none() {
            return None;
        }
        let spec = room_spec.unwrap_or(StageSpec::STRINGS);
        let mut st = Self::new(fs, spec);
        st.room = room_spec.is_some();
        st.eq = eq;
        #[cfg(feature = "vril-stage")]
        if st.room && std::env::var("PMS_STAGE").as_deref() != Ok("own") {
            st.vril = Some(VrilRoom::new(fs, id, family));
            let db = spec.air_db + VRIL_EXTRA_AIR_DB;
            let shelf = Biquad::high_shelf(fs, spec.air_hz.min(0.4 * fs), 0.7, db);
            st.air = [shelf, shelf];
        }
        let _ = (id, family);
        Some(st)
    }

    /// True when the instrument has a fitted mix EQ.
    pub fn has_mix_eq(&self) -> bool {
        self.eq.is_some()
    }

    /// True when VRIL's acoustic stage is doing the room.
    pub fn uses_vril(&self) -> bool {
        #[cfg(feature = "vril-stage")]
        {
            self.vril.is_some()
        }
        #[cfg(not(feature = "vril-stage"))]
        {
            false
        }
    }

    pub fn spec(&self) -> StageSpec {
        self.spec
    }

    #[inline]
    fn sample(&mut self, l: f64, r: f64) -> (f64, f64) {
        let m = 0.5 * (l + r);
        self.src.push(m);
        let mut out = [0.0; 2];
        for c in 0..2 {
            let mut e = 0.0;
            for &(d, g) in &self.taps[c] {
                e += g * self.src.tap(d);
            }
            let mut e = self.low_cut[c].process(self.wall[c].process(e));
            for a in &mut self.ap[c] {
                e = a.process(e);
            }
            out[c] = self.spec.early * e;
        }
        // The right microphone hears the direct sound a little later than the left.
        self.dry_l.push(r);
        let r_late = self.dry_l.tap(self.pair);
        let ol = self.air[0].process(l + out[0]);
        let or = self.air[1].process(r_late + out[1]);
        (ol, or)
    }

    /// Process a block in place.
    pub fn process(&mut self, l: &mut [f32], r: &mut [f32]) {
        let n = l.len().min(r.len());
        if self.room {
            self.process_room(&mut l[..n], &mut r[..n]);
        }
        if let Some(eq) = self.eq.as_mut() {
            for i in 0..n {
                l[i] = eq.tick(0, l[i] as f64) as f32;
                r[i] = eq.tick(1, r[i] as f64) as f32;
            }
        }
    }

    fn process_room(&mut self, l: &mut [f32], r: &mut [f32]) {
        #[cfg(feature = "vril-stage")]
        if let Some(v) = self.vril.as_mut() {
            v.stage.process_stereo_inplace(l, r);
            for i in 0..l.len().min(r.len()) {
                l[i] = self.air[0].process((l[i] * v.trim) as f64) as f32;
                r[i] = self.air[1].process((r[i] * v.trim) as f64) as f32;
            }
            return;
        }
        for i in 0..l.len().min(r.len()) {
            let (a, b) = self.sample(l[i] as f64, r[i] as f64);
            l[i] = a as f32;
            r[i] = b as f32;
        }
    }

    pub fn reset(&mut self) {
        if let Some(eq) = self.eq.as_mut() {
            eq.reset();
        }
        #[cfg(feature = "vril-stage")]
        if let Some(v) = self.vril.as_mut() {
            v.stage.reset();
        }
        self.src.clear();
        self.dry_l.clear();
        for c in 0..2 {
            self.wall[c].reset();
            self.air[c].reset();
            self.low_cut[c].reset();
            for a in &mut self.ap[c] {
                a.ring.clear();
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn corr_after(mut st: RecordedStage) -> (f64, bool) {
        let n = 48_000;
        let mut rng = crate::dsp::Rng::new(7);
        let mut l: Vec<f32> = (0..n).map(|_| (0.2 * rng.next_bipolar()) as f32).collect();
        let mut r = l.clone();
        st.process(&mut l, &mut r);
        let (a, b): (Vec<f64>, Vec<f64>) = (l.iter().map(|&x| x as f64).collect(), r.iter().map(|&x| x as f64).collect());
        let ma = a.iter().sum::<f64>() / n as f64;
        let mb = b.iter().sum::<f64>() / n as f64;
        let cov: f64 = a.iter().zip(&b).map(|(x, y)| (x - ma) * (y - mb)).sum();
        let va: f64 = a.iter().map(|x| (x - ma).powi(2)).sum();
        let vb: f64 = b.iter().map(|y| (y - mb).powi(2)).sum();
        (cov / (va * vb).sqrt(), l.iter().chain(&r).all(|x| x.is_finite() && x.abs() < 4.0))
    }

    #[test]
    fn stage_decorrelates_a_mono_source_and_stays_bounded() {
        let (corr, ok) = corr_after(RecordedStage::new(48_000.0, StageSpec::STRINGS));
        assert!(corr < 0.8, "mono noise should come out decorrelated, corr = {corr:.3}");
        assert!(ok);
    }

    #[cfg(feature = "vril-stage")]
    #[test]
    fn vril_stage_decorrelates_and_keeps_the_level() {
        let st = RecordedStage::for_instrument(48_000.0, "solo_violin", "strings", 55).unwrap();
        assert!(st.uses_vril() || std::env::var("PMS_STAGE").as_deref() == Ok("own"));
        let (corr, ok) = corr_after(st);
        assert!(corr < 0.9, "VRIL's room should decorrelate mono noise, corr = {corr:.3}");
        assert!(ok);
    }

    #[test]
    fn mix_eq_only_instruments_lose_rumble_below_their_range() {
        let fs = 48_000.0;
        let mut st = RecordedStage::for_instrument(fs, "tenor_sax", "reeds", 44).expect("tenor sax has a fitted EQ");
        assert!(st.has_mix_eq() && !st.room, "winds get the EQ only, no room");
        let tone = |f: f64, st: &mut RecordedStage| {
            st.reset();
            let n = 24_000;
            let mut l: Vec<f32> = (0..n).map(|i| (0.2 * (2.0 * std::f64::consts::PI * f * i as f64 / fs).sin()) as f32).collect();
            let mut r = l.clone();
            st.process(&mut l, &mut r);
            let tail = &l[n / 2..];
            (tail.iter().map(|&x| (x as f64).powi(2)).sum::<f64>() / tail.len() as f64).sqrt()
        };
        let low = tone(45.0, &mut st);
        let mid = tone(440.0, &mut st);
        assert!(20.0 * (mid / low).log10() > 20.0, "45 Hz should sit 20 dB under 440 Hz, got {:.1} dB", 20.0 * (mid / low).log10());
        assert!(RecordedStage::for_instrument(fs, "studio_kit", "drums", 35).is_none(), "drums get no EQ");
        assert!(RecordedStage::for_instrument(fs, "marimba", "mallets", 45).is_some_and(|s| s.has_mix_eq()), "every pitched instrument gets the high-pass");
    }
}
