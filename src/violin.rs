//! Complete Violin instrument (Solo or N-player Section) combining:
//!   - Physically modeled stick-slip `BowedString`
//!   - 28-mode `ViolinBody` resonator (with slight per-player body size variation)
//!   - Sympathetic open-string resonance (G3, D4, A4, E5)
//!   - Gentle stereo radiation & anti-clipping limiter

use crate::body::{SympatheticStrings, ViolinBody};
use crate::bowed_string::{BowedString, InstrumentKind, ViolinParams};
use crate::dsp::{Allpass1, Biquad, DelayLine, Rng, TWO_PI};
use crate::reverb::StageAmbience;

struct ViolinPlayer {
    /// Two physical strings per player so string-crossing legato (e.g. D4 -> A4)
    /// overlaps cleanly with the old string ringing out while the new string bows in,
    /// eliminating digital single-delay-line Doppler chirp!
    strings: [BowedString; 2],
    active_idx: usize,
    current_note: f64,
    body: ViolinBody,
    symp: SympatheticStrings,
    anti_phase: [Allpass1; 2],
    itd_l: DelayLine,
    itd_r: DelayLine,
    itd_samp_l: f64,
    itd_samp_r: f64,
    pan: f64, // -1..+1
    gain: f64,
    onset_spread_norm: f64,
}

pub struct ViolinEnsemble {
    fs: f64,
    players: Vec<ViolinPlayer>,
    ambience: StageAmbience,
    // Section-only (n > 1) ensemble warmth + air-absorption smoothing bus
    sec_warm_l: Biquad,
    sec_warm_r: Biquad,
    sec_air_l: Biquad,
    sec_air_r: Biquad,
    pub params: ViolinParams,
    pub timing_ms: f64,
}

impl ViolinEnsemble {
    /// Create a solo string (`num_players = 1`) or string section (`num_players = 2..12`).
    pub fn new(kind: InstrumentKind, fs: f64, num_players: usize, seed: u64) -> Self {
        let n = num_players.clamp(1, 16);
        let mut rng = Rng::new(seed);
        let mut players = Vec::with_capacity(n);

        for i in 0..n {
            let p_seed = seed ^ ((i as u64 + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15));
            let mut s0 = BowedString::new(kind, fs, p_seed);
            let mut s1 = BowedString::new(kind, fs, p_seed ^ 0xA5A5_5A5A_F0F0_0F0F);

            // Physical instrument-to-instrument variation in a section
            let (body_scale, pan, detune, pos_off, pres_off, vib_ph, drift_r, drift_d) = if n == 1
            {
                (1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.21, 0.35)
            } else {
                let frac = (i as f64 / (n - 1) as f64) * 2.0 - 1.0;
                (
                    1.0 + rng.next_bipolar() * 0.065, // +/- 6.5% body-size dispersion smooths Q=8..16 modes
                    frac * 0.78,                      // calibrated section stage width
                    rng.next_bipolar() * 7.5,         // +/- 7.5 cents ensemble pitch spread
                    rng.next_bipolar() * 0.022,
                    rng.next_bipolar() * 0.065,
                    rng.next_unipolar() * TWO_PI,
                    0.14 + rng.next_unipolar() * 0.24,
                    1.6 + rng.next_unipolar() * 2.6,
                )
            };

            s0.set_humanize(detune, pos_off, pres_off, vib_ph, drift_r, drift_d);
            s1.set_humanize(detune, pos_off, pres_off, vib_ph, drift_r, drift_d);

            // Binaural stage ITD micro-delay (+/- 0.14 ms max) for frequency-dependent HF decorrelation
            let itd_max_samp = 0.00014 * fs;
            let itd_samp = pan.abs() * itd_max_samp;
            let (itd_samp_l, itd_samp_r) = if n == 1 {
                (0.0, 0.0)
            } else if pan > 0.0 {
                (itd_samp, 0.0)
            } else {
                (0.0, itd_samp)
            };
            let max_itd = (itd_max_samp.ceil() as usize) + 8;

            let ap_a = 0.25 + 0.45 * rng.next_unipolar();
            let ap_b = -0.25 - 0.45 * rng.next_unipolar();
            players.push(ViolinPlayer {
                strings: [s0, s1],
                active_idx: 0,
                current_note: 69.0,
                body: ViolinBody::new(fs, kind, body_scale),
                symp: SympatheticStrings::new(fs, kind),
                anti_phase: [Allpass1::new(ap_a), Allpass1::new(ap_b)],
                itd_l: DelayLine::new(max_itd),
                itd_r: DelayLine::new(max_itd),
                itd_samp_l,
                itd_samp_r,
                pan,
                gain: 1.0 / (n as f64).sqrt(),
                onset_spread_norm: if n == 1 { 0.0 } else { rng.next_unipolar() },
            });
        }

        // Section-only ensemble warmth + distance air-absorption roll-off (bypassed when n == 1)
        let (sec_warm, sec_air) = if n == 1 {
            (Biquad::bypass(), Biquad::bypass())
        } else {
            match kind {
                InstrumentKind::Violin => (
                    Biquad::peaking(fs, 310.0, 0.75, 2.2),
                    Biquad::high_shelf(fs, 2400.0, 0.65, -5.5),
                ),
                InstrumentKind::Viola => (
                    Biquad::peaking(fs, 210.0, 0.75, 3.0),
                    Biquad::high_shelf(fs, 2800.0, 0.65, -3.5),
                ),
                InstrumentKind::Cello => (
                    Biquad::peaking(fs, 165.0, 0.75, 2.5),
                    Biquad::high_shelf(fs, 1600.0, 0.65, -5.0),
                ),
                InstrumentKind::Bass => (
                    Biquad::peaking(fs, 105.0, 0.75, 3.5),
                    Biquad::high_shelf(fs, 1100.0, 0.65, -6.5),
                ),
            }
        };

        let mut params = ViolinParams::default();
        if n > 1 {
            params.mic_spread = 0.82; // matches SWAM S/M = -8.0 dB, L/R corr = 0.73
            params.room_size = 0.92;  // matches SWAM section RT60 (1.35..2.0 s)
        }
        let timing_ms = if n == 1 {
            0.0
        } else {
            match kind {
                InstrumentKind::Violin => 18.0,
                InstrumentKind::Viola => 20.0,
                InstrumentKind::Cello => 24.0,
                InstrumentKind::Bass => 28.0,
            }
        };

        Self {
            fs,
            players,
            ambience: StageAmbience::new(fs),
            sec_warm_l: sec_warm,
            sec_warm_r: sec_warm,
            sec_air_l: sec_air,
            sec_air_r: sec_air,
            params,
            timing_ms,
        }
    }

    pub fn note_on(&mut self, note: f64, velocity: f64) {
        let p = self.params;
        for pl in &mut self.players {
            let delay_samples = (pl.onset_spread_norm * self.timing_ms * 0.001 * self.fs) as usize;
            // If current string is already ringing, release it and bow cleanly on the fresh string
            if pl.strings[pl.active_idx].is_active() {
                pl.strings[pl.active_idx].note_off();
                pl.active_idx = 1 - pl.active_idx;
            }
            pl.strings[pl.active_idx].note_on(note, velocity, &p, delay_samples);
            pl.current_note = note;
        }
    }

    /// Divisi / double-stop chord: distributes `notes` across section players
    /// (SWAM Bow Polyphony / Divisi).
    pub fn chord_on(&mut self, notes: &[f64], velocity: f64) {
        if notes.is_empty() {
            return;
        }
        let p = self.params;
        for (i, pl) in self.players.iter_mut().enumerate() {
            let note = notes[i % notes.len()];
            let delay_samples = (pl.onset_spread_norm * self.timing_ms * 0.001 * self.fs) as usize;
            let other = 1 - pl.active_idx;
            pl.strings[other].note_off();
            pl.strings[pl.active_idx].note_on(note, velocity, &p, delay_samples);
            pl.current_note = note;
        }
    }

    /// Acoustic legato transition: uses authentic dual-string overlap crossfade
    /// (zero Doppler pitch-chirp!) for intervals >= 3 semitones or string crossings,
    /// and crisp finger-drop on the same string for 1-2 semitone steps.
    pub fn glide_to(&mut self, note: f64) {
        let p = self.params;
        for pl in &mut self.players {
            let interval = (note - pl.current_note).abs();
            if interval >= 2.5 {
                // Authentic string crossing: old string rings out while new string bows in!
                pl.strings[pl.active_idx].note_off();
                pl.active_idx = 1 - pl.active_idx;
                let delay_samples =
                    (pl.onset_spread_norm * self.timing_ms * 0.001 * self.fs) as usize;
                pl.strings[pl.active_idx].note_on(note, 0.72, &p, delay_samples);
            } else {
                // Same-string finger drop (1-2 semitones)
                pl.strings[pl.active_idx].glide_to(note, &p);
            }
            pl.current_note = note;
        }
    }

    pub fn rebow(&mut self) {
        for pl in &mut self.players {
            pl.strings[pl.active_idx].rebow();
        }
    }

    pub fn note_off(&mut self) {
        for pl in &mut self.players {
            pl.strings[0].note_off();
            pl.strings[1].note_off();
        }
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let len = out_l.len().min(out_r.len());
        let p = self.params;

        let is_section = self.players.len() > 1;
        let base_ap = if is_section { 0.18 } else { 0.0 };
        let ap_mix = (base_ap + p.divisi_anti_phase.clamp(0.0, 1.0) * (1.0 - base_ap)).clamp(0.0, 1.0);

        for pl in &mut self.players {
            pl.body.update_controls(p.brightness, p.fullness, p.sordino);
            // Constant-power pan
            let angle = (pl.pan + 1.0) * 0.25 * std::f64::consts::PI;
            let lg = angle.cos() * pl.gain * p.volume;
            let rg = angle.sin() * pl.gain * p.volume;

            for i in 0..len {
                let bridge =
                    pl.strings[0].process_sample(&p) + pl.strings[1].process_sample(&p);
                let symp = if p.sympathetic > 1e-4 {
                    pl.symp.process(bridge) * p.sympathetic
                } else {
                    0.0
                };
                let (mut bl, mut br) = if p.raw_bridge {
                    (bridge, bridge)
                } else {
                    pl.body.process_stereo(bridge + symp)
                };
                if is_section {
                    pl.itd_l.write(bl);
                    pl.itd_r.write(br);
                    if pl.itd_samp_l > 0.5 {
                        bl = pl.itd_l.read_linear(pl.itd_samp_l);
                    }
                    if pl.itd_samp_r > 0.5 {
                        br = pl.itd_r.read_linear(pl.itd_samp_r);
                    }
                }
                if ap_mix > 1e-4 {
                    let dl = pl.anti_phase[0].process(bl);
                    let dr = pl.anti_phase[1].process(br);
                    bl = bl * (1.0 - ap_mix) + dl * ap_mix;
                    br = br * (1.0 - ap_mix) + dr * ap_mix;
                }
                out_l[i] += (bl * lg) as f32;
                out_r[i] += (br * rg) as f32;
            }
        }

        if is_section && !p.raw_bridge {
            for i in 0..len {
                let l = self.sec_air_l.process(self.sec_warm_l.process(out_l[i] as f64));
                let r = self.sec_air_r.process(self.sec_warm_r.process(out_r[i] as f64));
                out_l[i] = l as f32;
                out_r[i] = r as f32;
            }
        }

        // Stage ambience (early reflections + modulated FDN hall + 2D stage) & soft limiter
        self.ambience.amount = p.ambience;
        self.ambience.room_size = p.room_size;
        self.ambience.source_angle = p.source_angle;
        self.ambience.source_distance = p.source_distance;
        self.ambience.mic_spread = p.mic_spread;
        self.ambience.update();

        for i in 0..len {
            let (al, ar) = self.ambience.process_stereo(out_l[i] as f64, out_r[i] as f64);
            out_l[i] = soft_limit(al as f32);
            out_r[i] = soft_limit(ar as f32);
        }
    }
}

#[inline]
fn soft_limit(x: f32) -> f32 {
    let ax = x.abs();
    if ax <= 0.85 {
        x
    } else {
        x.signum() * (0.85 + 0.14 * ((ax - 0.85) / 0.14).tanh())
    }
}
