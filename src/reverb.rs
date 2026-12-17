//! Studio Booth Early Reflections + Stage Early Reflections + 16-channel
//! modulated Householder Feedback Delay Network (FDN) + Cardioid/Condenser
//! `MicCapsuleFilter` + wired `AcousticSpaceFloor` modelling a close-mic'd
//! wooden studio booth transitioning smoothly into a warm wooden concert hall
//! and open-air outdoor field.

use crate::dsp::{Biquad, DelayLine, OnePole, TWO_PI};
use crate::non_note::{AcousticSpaceFloor, SpaceFloorProfile};

const N_FDN: usize = 16;
const N_BOOTH_ER: usize = 10;

// 16 mutually coprime base delay lengths in ms (mean = 53.95 ms) for ultra-dense,
// metallic-free late reverberation across studio booth, concert hall, and outdoor spaces.
const FDN_BASE_MS: [f64; N_FDN] = [
    19.3, 23.1, 27.7, 31.3, 35.9, 40.7, 44.3, 49.1,
    53.7, 58.9, 64.1, 70.3, 76.1, 82.7, 89.3, 96.7,
];

/// Zero-allocation physical microphone capsule & proximity filter modelling a
/// studio cardioid/condenser mic (e.g., U87 / KM84):
/// - Zero-DC cardioid proximity warmth (`35–145 Hz`) that tapers smoothly with distance.
/// - Gentle condenser capsule presence/air silk shaping (`~4.8 kHz`, bounded within ±0.8 dB).
pub struct MicCapsuleFilter {
    prox_hi_l: OnePole,
    prox_hi_r: OnePole,
    prox_lo_l: OnePole,
    prox_lo_r: OnePole,
    silk_lp_l: OnePole,
    silk_lp_r: OnePole,
    prox_gain: f64,
    silk_gain: f64,
}

impl MicCapsuleFilter {
    pub fn new(fs: f64) -> Self {
        let mut prox_hi_l = OnePole::new();
        let mut prox_hi_r = OnePole::new();
        prox_hi_l.set_cutoff(fs, 102.0);
        prox_hi_r.set_cutoff(fs, 102.0);

        let mut prox_lo_l = OnePole::new();
        let mut prox_lo_r = OnePole::new();
        prox_lo_l.set_cutoff(fs, 35.0);
        prox_lo_r.set_cutoff(fs, 35.0);

        let mut silk_lp_l = OnePole::new();
        let mut silk_lp_r = OnePole::new();
        silk_lp_l.set_cutoff(fs, 4800.0);
        silk_lp_r.set_cutoff(fs, 4800.0);

        Self {
            prox_hi_l,
            prox_hi_r,
            prox_lo_l,
            prox_lo_r,
            silk_lp_l,
            silk_lp_r,
            prox_gain: 0.0,
            silk_gain: 0.0,
        }
    }

    #[inline]
    pub fn update(&mut self, amt: f64, dist: f64, open_blend: f64) {
        // Cardioid proximity low-shelf warmth (70..160 Hz, zero DC):
        // strongest at close-mic studio settings, tapering smoothly at far distance / open air.
        let prox_env = smoothstep(0.0, 0.12, amt) * (1.0 - 0.35 * open_blend);
        self.prox_gain = (0.70 * prox_env * (1.0 - 0.65 * dist)).clamp(0.0, 0.70);

        // Gentle U87/KM84 condenser upper-air silk tilt: slight warm roll-off as room/distance grows,
        // bounded strictly within [-0.08, +0.06] (~±0.6 dB) to prevent harshness or comb coloration.
        let close_studio = smoothstep(0.0, 0.15, amt) * (1.0 - open_blend) * (1.0 - dist);
        let far_air = open_blend * (0.4 + 0.6 * dist);
        self.silk_gain = (0.045 * close_studio - 0.065 * far_air).clamp(-0.08, 0.06);
    }

    #[inline]
    pub fn process_stereo(&mut self, in_l: f64, in_r: f64) -> (f64, f64) {
        let prox_l = self.prox_hi_l.process(in_l) - self.prox_lo_l.process(in_l);
        let prox_r = self.prox_hi_r.process(in_r) - self.prox_lo_r.process(in_r);
        let base_l = in_l + self.prox_gain * prox_l;
        let base_r = in_r + self.prox_gain * prox_r;

        let hi_l = base_l - self.silk_lp_l.process(base_l);
        let hi_r = base_r - self.silk_lp_r.process(base_r);
        (base_l + self.silk_gain * hi_l, base_r + self.silk_gain * hi_r)
    }
}

// Dedicated dense 10-tap wooden studio booth early-reflection bank (3.1 .. 28.4 ms):
// alternating L/R wall dominance and decorrelated polarity for natural close-mic'd
// wooden studio fullness and 3D chestiness before the late FDN tail dominates.
const BOOTH_ER_TAPS: [(f64, f64, f64); N_BOOTH_ER] = [
    (3.1, 0.34, -0.17),
    (5.4, 0.17, 0.33),
    (7.9, -0.29, 0.16),
    (10.7, -0.15, -0.28),
    (13.8, 0.25, -0.14),
    (17.2, 0.13, 0.24),
    (20.5, -0.21, 0.12),
    (23.9, -0.11, -0.20),
    (26.8, 0.17, -0.10),
    (28.4, 0.10, 0.17),
];

// Gentle warm wood-absorption 1-pole damping cutoff on studio booth early reflections
const BOOTH_WOOD_LP_HZ: f64 = 4500.0;

// Early reflection tap times (ms) and stereo gains modelling a wood stage
const ER_TAPS: [(f64, f64, f64); 8] = [
    (4.3, 0.42, 0.18),
    (7.1, 0.20, 0.40),
    (11.4, -0.34, 0.24),
    (15.8, 0.22, -0.32),
    (21.2, 0.26, 0.16),
    (27.5, -0.18, 0.25),
    (34.1, 0.19, -0.17),
    (41.8, -0.14, -0.18),
];

pub struct StageAmbience {
    fs: f64,
    er_l: DelayLine,
    er_r: DelayLine,
    booth_lp_l: OnePole,
    booth_lp_r: OnePole,
    mic_capsule: MicCapsuleFilter,
    fdn_delays: [DelayLine; N_FDN],
    fdn_lo_lps: [OnePole; N_FDN],
    fdn_lps: [OnePole; N_FDN],
    fdn_hp: Biquad,
    air_lp_l: OnePole,
    air_lp_r: OnePole,
    space_floor: AcousticSpaceFloor,
    space_floor_override: Option<SpaceFloorProfile>,
    last_room_pressure: f64,
    cached_size: f64,
    cached_amount: f64,
    cached_damping: f64,
    cached_distance: f64,
    cached_space_floor: f64,
    fdn_gains_lo: [f64; N_FDN],
    fdn_gains: [f64; N_FDN],
    fdn_gains_hf: [f64; N_FDN],
    fdn_inj: f64,
    open_blend: f64,
    lfo_phase: [f64; N_FDN],
    lfo_rate: [f64; N_FDN],
    pub amount: f64,            // 0.0 (dry) .. 1.0 (lush hall / open-air)
    pub room_size: f64,         // 0.35 .. 1.5
    pub damping: f64,           // 0.0 (bright) .. 1.0 (warm/absorbed)
    pub source_angle: f64,      // -1.0 (left) .. +1.0 (right)
    pub source_distance: f64,   // 0.0 (close) .. 1.0 (far)
    pub mic_spread: f64,        // 0.0 (mono) .. 1.0 (wide stereo)
    /// Explicit opt-in acoustic space air-floor level `[0.0, 1.0]` (default `0.0`,
    /// preserving strict zero-input passivity and bit-dry anechoic renders).
    /// Forced to exact `0.0` whenever `amount <= 0.05`; bounded strictly `< -46 dBFS`.
    pub space_floor_level: f64,
}

#[inline]
fn smoothstep(edge0: f64, edge1: f64, x: f64) -> f64 {
    let t = ((x - edge0) / (edge1 - edge0)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

impl StageAmbience {
    pub fn new(fs: f64) -> Self {
        let max_er = (fs * 0.08) as usize + 16;
        let max_fdn = (fs * 0.18) as usize + 32;

        let fdn_delays = std::array::from_fn(|_| DelayLine::new(max_fdn));
        let mut fdn_lo_lps = [OnePole::new(); N_FDN];
        for lp in &mut fdn_lo_lps {
            lp.set_cutoff(fs, 310.0);
        }
        let mut fdn_lps = [OnePole::new(); N_FDN];
        for lp in &mut fdn_lps {
            lp.set_cutoff(fs, 4200.0);
        }

        let mut lfo_phase = [0.0; N_FDN];
        let mut lfo_rate = [0.0; N_FDN];
        for i in 0..N_FDN {
            lfo_phase[i] = i as f64 * 0.618_033_988_7 * TWO_PI;
            lfo_rate[i] = 0.17 + i as f64 * 0.043;
        }

        let mut s = Self {
            fs,
            er_l: DelayLine::new(max_er),
            er_r: DelayLine::new(max_er),
            booth_lp_l: OnePole::new(),
            booth_lp_r: OnePole::new(),
            mic_capsule: MicCapsuleFilter::new(fs),
            fdn_delays,
            fdn_lo_lps,
            fdn_lps,
            // Sub-sonic 38 Hz DC/rumble guard preserves 80-250 Hz acoustic space & outdoor warmth
            fdn_hp: Biquad::highpass(fs, 38.0, 0.707),
            air_lp_l: OnePole::new(),
            air_lp_r: OnePole::new(),
            space_floor: AcousticSpaceFloor::new(SpaceFloorProfile::IndoorRoom, fs, 0x57A6_E410),
            space_floor_override: None,
            last_room_pressure: 0.0,
            cached_size: -1.0,
            cached_amount: -1.0,
            cached_damping: -1.0,
            cached_distance: -1.0,
            cached_space_floor: -1.0,
            fdn_gains_lo: [0.78; N_FDN],
            fdn_gains: [0.74; N_FDN],
            fdn_gains_hf: [0.60; N_FDN],
            fdn_inj: 0.28,
            open_blend: 0.0,
            lfo_phase,
            lfo_rate,
            amount: 0.45,
            room_size: 0.85,
            damping: 0.52,
            source_angle: 0.0,
            source_distance: 0.30,
            mic_spread: 0.70,
            space_floor_level: 0.0,
        };
        s.update();
        s
    }

    /// Explicitly configure the wired [`AcousticSpaceFloor`] profile and normalized level `[0.0, 1.0]`.
    pub fn set_space_floor(&mut self, profile: SpaceFloorProfile, level: f64) {
        self.space_floor_override = Some(profile);
        self.space_floor.set_profile(profile);
        self.space_floor_level = if level.is_finite() {
            level.clamp(0.0, 1.0)
        } else {
            0.0
        };
        self.cached_space_floor = -1.0;
    }

    /// Enable auto-profile [`AcousticSpaceFloor`] (`IndoorRoom` for `amount < 0.60`,
    /// `OutdoorAir` for `amount >= 0.60`, exact `0.0` for `amount <= 0.05`).
    pub fn set_space_floor_auto(&mut self, level: f64) {
        self.space_floor_override = None;
        self.space_floor_level = if level.is_finite() {
            level.clamp(0.0, 1.0)
        } else {
            0.0
        };
        self.cached_space_floor = -1.0;
    }

    pub fn update(&mut self) {
        let amt = self.amount.clamp(0.0, 1.0);
        let size = self.room_size.clamp(0.35, 1.5);
        let damp = self.damping.clamp(0.0, 1.0);
        let dist = self.source_distance.clamp(0.0, 1.0);
        let sf_lvl = if self.space_floor_level.is_finite() {
            self.space_floor_level.clamp(0.0, 1.0)
        } else {
            0.0
        };
        self.refresh_space_params(amt, size, damp, dist, sf_lvl);
    }

    #[inline]
    fn refresh_space_params(&mut self, amt: f64, size: f64, damp: f64, dist: f64, sf_lvl: f64) {
        self.cached_amount = amt;
        self.cached_size = size;
        self.cached_damping = damp;
        self.cached_distance = dist;
        self.cached_space_floor = sf_lvl;

        // Smooth acoustic-space regime transition:
        //   amt <= 0.0:        bit-dry mono bypass
        //   amt in 0.05..0.45: Studio Booth (dense wooden ERs + cardioid mic-proximity warmth)
        //   amt in 0.55..1.00: Large Hall / Open-Air Field (long LF RT60 + air-absorption HF roll-off)
        let open_blend = smoothstep(0.45, 0.85, amt);
        self.open_blend = open_blend;

        // Update physical cardioid/condenser capsule filter (proximity + U87/KM84 silk air)
        self.mic_capsule.update(amt, dist, open_blend);

        // Wire AcousticSpaceFloor: strictly 0.0 in anechoic/dry (amt <= 0.05) or when opted out;
        // smoothly fades in above room > 0.25, capped so RMS stays strictly < -46 dBFS.
        if amt <= 0.05 || sf_lvl <= 0.0 {
            self.space_floor.set_level(0.0);
        } else {
            let target_profile = self.space_floor_override.unwrap_or(if amt >= 0.60 {
                SpaceFloorProfile::OutdoorAir
            } else {
                SpaceFloorProfile::IndoorRoom
            });
            if self.space_floor.profile() != target_profile {
                self.space_floor.set_profile(target_profile);
            }
            let room_gate = smoothstep(0.25, 0.58, amt);
            // Cap normalized floor level <= 0.62 so calibrated output stays strictly < -46 dBFS RMS
            self.space_floor.set_level((room_gate * sf_lvl * 0.62).clamp(0.0, 0.62));
        }

        // Air-absorption & wall-damping HF crossover in the FDN feedback loop
        // (approximates ISO 9613-1 exp(-alpha * f^2 * d) loss in halls and outdoors).
        let fc_hf = (5400.0 - 2000.0 * damp - 1200.0 * open_blend).clamp(2200.0, 5400.0);
        for lp in &mut self.fdn_lps {
            lp.set_cutoff(self.fs, fc_hf);
        }

        // Gentle warm 4.5 kHz 1-pole wood-absorption damping on studio booth ER taps
        self.booth_lp_l.set_cutoff(self.fs, BOOTH_WOOD_LP_HZ);
        self.booth_lp_r.set_cutoff(self.fs, BOOTH_WOOD_LP_HZ);

        // Distance-dependent ISO 9613-1 air absorption on direct/early field
        // (transparent at close studio distance; rolls off highs cleanly at far distances).
        let air_fc = (20_000.0 / (1.0 + 1.65 * dist)).clamp(4000.0, 20_000.0);
        self.air_lp_l.set_cutoff(self.fs, air_fc);
        self.air_lp_r.set_cutoff(self.fs, air_fc);

        self.update_fdn_gains(size, amt, damp, open_blend);
    }

    #[inline]
    fn update_fdn_gains(&mut self, size: f64, amt: f64, damp: f64, open_blend: f64) {
        let u = ((size - 0.35) / 1.15).clamp(0.0, 1.0);
        // 3-band Jot per-line FDN gain law: g_band_i = 10^(-3 * tau_i / RT60_band).
        // Studio Booth (amt < 0.45): warm, controlled wooden booth tail (~0.25..2.0 s).
        // Large Hall / Open-Air (amt 0.55..1.0): smooth long RT60 (~3.4..4.5 s mid, up to ~5.5 s LF)
        // with strictly passive ordering 0 <= g_hf <= g_mid <= g_lo <= 0.988.
        let rt60_base = 0.28 * (3.65 / 0.28_f64).powf(u) * (1.0 + 0.20 * u * u * u);
        let regime_scale = 0.84 + 0.16 * smoothstep(0.15, 0.55, amt) + 0.20 * open_blend * u;
        let rt60_mid = (rt60_base * regime_scale).clamp(0.20, 4.55);

        // Long-wavelength propagation (< 260 Hz) attenuates far less over distance outdoors & in halls
        let rt60_lo = (rt60_mid * (1.18 + 0.30 * open_blend)).clamp(rt60_mid, 5.6);

        // High-frequency air absorption (> fc_hf): faster decay as damping, size, and openness rise
        let hf_ratio = (0.64 - 0.34 * damp - 0.16 * open_blend - 0.08 * u).clamp(0.16, 0.74);
        let rt60_hf = (rt60_mid * hf_ratio).clamp(0.08, rt60_mid);

        for i in 0..N_FDN {
            let tau_s = FDN_BASE_MS[i] * 0.001 * size;
            let g_lo = 10.0_f64.powf(-3.0 * tau_s / rt60_lo).clamp(0.0, 0.988);
            let g_mid = 10.0_f64.powf(-3.0 * tau_s / rt60_mid).clamp(0.0, g_lo);
            let g_hf = 10.0_f64.powf(-3.0 * tau_s / rt60_hf).clamp(0.0, g_mid);
            self.fdn_gains_lo[i] = g_lo;
            self.fdn_gains[i] = g_mid;
            self.fdn_gains_hf[i] = g_hf;
        }
        // Compensate steady-state FDN energy buildup at long RT60s to prevent clipping
        let tau_avg = 0.05395 * size;
        let g_avg = 10.0_f64.powf(-3.0 * tau_avg / rt60_mid).clamp(0.0, 0.985);
        let energy_norm = ((1.0 - g_avg * g_avg) / (1.0 - 0.74 * 0.74))
            .max(0.0)
            .sqrt()
            .clamp(0.55, 1.0);
        self.fdn_inj = 0.28 * energy_norm;
    }

    /// Band-limited acoustic room pressure from the previous sample (for cross-instrument
    /// sympathetic string coupling).
    #[inline]
    pub fn last_room_pressure(&self) -> f64 {
        self.last_room_pressure
    }

    #[inline]
    pub fn process_stereo(&mut self, in_l: f64, in_r: f64) -> (f64, f64) {
        if self.amount <= 0.0 {
            self.last_room_pressure = 0.0;
            return (in_l, in_r);
        }

        let amt = self.amount.clamp(0.0, 1.0);
        let size = self.room_size.clamp(0.35, 1.5);
        let damp = self.damping.clamp(0.0, 1.0);
        let dist = self.source_distance.clamp(0.0, 1.0);
        let sf_lvl = if self.space_floor_level.is_finite() {
            self.space_floor_level.clamp(0.0, 1.0)
        } else {
            0.0
        };
        if (size - self.cached_size).abs() > 1e-6
            || (amt - self.cached_amount).abs() > 1e-6
            || (damp - self.cached_damping).abs() > 1e-6
            || (dist - self.cached_distance).abs() > 1e-6
            || (sf_lvl - self.cached_space_floor).abs() > 1e-6
        {
            self.refresh_space_params(amt, size, damp, dist, sf_lvl);
        }

        // Physical cardioid/condenser capsule & proximity filter (bypassed bit-identically at amt <= 0)
        let (warm_l, warm_r) = self.mic_capsule.process_stereo(in_l, in_r);

        self.er_l.write(warm_l);
        self.er_r.write(warm_r);

        let ang = self.source_angle.clamp(-1.0, 1.0);
        let g_ang_l = (1.0 - 0.22 * ang).clamp(0.55, 1.35);
        let g_ang_r = (1.0 + 0.22 * ang).clamp(0.55, 1.35);

        // 1a. Dense 10-tap wooden studio booth early-reflection bank (3.1 .. 28.4 ms)
        //     with alternating L/R decorrelated polarity and warm 4.5 kHz wood absorption.
        let booth_size = 0.80 + 0.25 * size;
        let mut booth_l = 0.0;
        let mut booth_r = 0.0;
        for (idx, &(ms, gl, gr)) in BOOTH_ER_TAPS.iter().enumerate() {
            let wall_shift = if idx % 2 == 0 { -ang * 0.6 } else { ang * 0.6 };
            let d_l = ((ms * booth_size + wall_shift) * 0.001 * self.fs).max(2.0);
            let d_r = ((ms * booth_size - wall_shift) * 0.001 * self.fs).max(2.0);
            booth_l += self.er_l.read_cubic(d_l) * gl * g_ang_l;
            booth_r += self.er_r.read_cubic(d_r) * gr * g_ang_r;
        }
        booth_l = self.booth_lp_l.process(booth_l) * 0.44;
        booth_r = self.booth_lp_r.process(booth_r) * 0.44;

        // 1b. Pose-dependent Stereo Stage Early Reflections (angle shifts left/right wall
        //     delays & gains; distance shifts pre-delay and direct-to-reflection ratio).
        let mut er_out_l = 0.0;
        let mut er_out_r = 0.0;
        for (idx, &(ms, gl, gr)) in ER_TAPS.iter().enumerate() {
            let wall_shift = if idx % 2 == 0 { -ang * 1.8 } else { ang * 1.8 };
            let d_l = ((ms * size + wall_shift + dist * 2.5) * 0.001 * self.fs).max(2.0);
            let d_r = ((ms * size - wall_shift + dist * 2.5) * 0.001 * self.fs).max(2.0);
            er_out_l += self.er_l.read_cubic(d_l) * gl * g_ang_l;
            er_out_r += self.er_r.read_cubic(d_r) * gr * g_ang_r;
        }
        er_out_l *= 0.42;
        er_out_r *= 0.42;

        // 2. 16-channel modulated Householder FDN tail with strictly passive 3-band Jot absorption
        //    (warm 80-250 Hz low-frequency modal sustain + air-absorbed HF roll-off).
        let in_l_fdn = warm_l + er_out_l * 0.22 + booth_l * 0.16;
        let in_r_fdn = warm_r + er_out_r * 0.22 + booth_r * 0.16;
        let mono_hp = self.fdn_hp.process(0.5 * (in_l_fdn + in_r_fdn));
        let side_in = 0.5 * (in_l_fdn - in_r_fdn);

        let mut x = [0.0; N_FDN];
        let mut x_fb = [0.0; N_FDN];
        for i in 0..N_FDN {
            self.lfo_phase[i] += TWO_PI * self.lfo_rate[i] / self.fs;
            if self.lfo_phase[i] >= TWO_PI {
                self.lfo_phase[i] -= TWO_PI;
            }
            let mod_samp = 3.2 * self.lfo_phase[i].sin();
            let d = (FDN_BASE_MS[i] * 0.001 * size * self.fs + mod_samp).max(4.0);
            let s = self.fdn_delays[i].read_cubic(d);
            let lo = self.fdn_lo_lps[i].process(s);
            let hf = self.fdn_lps[i].process(s);
            let g_lo = self.fdn_gains_lo[i];
            let g_mid = self.fdn_gains[i];
            let g_hf = self.fdn_gains_hf[i];
            // Strictly passive convex combination: g_lo >= g_mid >= g_hf >= 0 => |H(e^jw)| <= g_lo < 1
            x_fb[i] = g_hf * s + (g_mid - g_hf) * hf + (g_lo - g_mid) * lo;
            // In large halls / open-air spaces (open_blend > 0), long-wavelength ground/wall
            // reflections preserve warm low-frequency (< 310 Hz) tail energy without bloating midband wash.
            x[i] = x_fb[i] + (0.68 * self.open_blend) * lo;
        }

        // Fast 16-channel orthonormal cyclic Householder mixing matrix (~32 FLOPs, zero heap alloc)
        let mixed = householder16(x_fb);
        let side_inj = 0.65 + 0.25 * self.open_blend;
        for i in 0..N_FDN {
            // Balanced even/odd L/R injection: alternating-sign tapout cancels coherent direct surge
            // while preserving rich, fully diffused 16-channel stereo reverb bloom.
            let ch_in = if (i & 1) == 0 {
                mono_hp + side_in * side_inj
            } else {
                -(mono_hp - side_in * side_inj)
            };
            self.fdn_delays[i].write(mixed[i] + ch_in * self.fdn_inj);
        }

        // Energy-matched 16-channel stereo tapout (0.32 / sqrt(2) = 0.2263)
        let tail_l = (x[0] - x[2] + x[4] - x[6] + x[8] - x[10] + x[12] - x[14]) * 0.2263;
        let tail_r = (x[1] - x[3] + x[5] - x[7] + x[9] - x[11] + x[13] - x[15]) * 0.2263;

        // 2D stage positioning: angle pans dry signal, distance shifts dry/wet balance and
        // applies ISO air absorption, mic_spread scales stereo width via M/S matrix.
        let air_l = self.air_lp_l.process(warm_l);
        let air_r = self.air_lp_r.process(warm_r);
        let wet = (amt * (0.65 + 0.55 * dist)).clamp(0.0, 1.0);
        // Smooth concave booth gain: brings up warm close-mic'd wooden studio fullness
        // at moderate room (0.12..0.45) before the late FDN hall/open-air tail dominates.
        let booth_env = ((amt / (amt + 0.22)) * 1.22).clamp(0.0, 1.0);
        let booth_wet = booth_env * (0.82 - 0.18 * dist);
        let tail_wet = wet * (0.45 + 0.55 * amt);
        let tail_scale = 0.65;
        let dist_eff = dist * (amt / 0.05).min(1.0);
        let dry = ((1.0 - 0.35 * wet) * (1.0 - 0.30 * dist_eff)).max(0.35);

        let pan_ang = (ang + 1.0) * 0.25 * std::f64::consts::PI;
        let dry_l = air_l * pan_ang.cos() * 1.41421356 * dry;
        let dry_r = air_r * pan_ang.sin() * 1.41421356 * dry;

        let er_mix_l = booth_l * booth_wet + er_out_l * 0.48 * wet;
        let er_mix_r = booth_r * booth_wet + er_out_r * 0.48 * wet;
        self.last_room_pressure = 0.25 * (er_mix_l + er_mix_r + (tail_l + tail_r) * tail_wet);

        let raw_l = dry_l + er_mix_l + tail_l * tail_scale * tail_wet;
        let raw_r = dry_r + er_mix_r + tail_r * tail_scale * tail_wet;

        // Smooth stereo widening in large hall / outdoor field (room >= 0.65) while keeping
        // studio booth (amt <= 0.45) and dry mono untouched.
        let outdoor_spread = 1.0 + 0.22 * smoothstep(0.55, 0.85, amt);
        let spread = (self.mic_spread.clamp(0.0, 1.25) * outdoor_spread).clamp(0.0, 1.45);
        let mid = 0.5 * (raw_l + raw_r);
        let side = 0.5 * (raw_l - raw_r) * spread;

        // Optional wired AcousticSpaceFloor (exact 0.0 when disabled or amt <= 0.05)
        let (fl, fr) = self.space_floor.tick_stereo();
        (mid + side + fl, mid - side + fr)
    }
}

/// Fast 16-channel orthonormal cyclic Householder reflection matrix:
/// `v[(i + 1) & 15] = x[i] - (2 / 16) * sum(x)` — 33 FLOPs, zero heap allocs,
/// strictly lossless (`||v||_2 == ||x||_2`) with zero self-loop flutter echo.
#[inline]
fn householder16(x: [f64; N_FDN]) -> [f64; N_FDN] {
    let mut sum = 0.0;
    for &v in &x {
        sum += v;
    }
    let s = 0.125 * sum;
    let mut out = [0.0; N_FDN];
    for i in 0..N_FDN {
        out[(i + 1) & 15] = x[i] - s;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn amount_zero_is_bit_dry() {
        let fs = 48_000.0;
        let mut amb = StageAmbience::new(fs);
        amb.amount = 0.0;
        amb.update();

        for i in 0..2048 {
            let in_l = ((i as f64) * 0.031).sin() * 0.7;
            let in_r = ((i as f64) * 0.047).cos() * 0.5;
            let (out_l, out_r) = amb.process_stereo(in_l, in_r);
            assert_eq!(out_l.to_bits(), in_l.to_bits(), "L not bit-dry at i={i}");
            assert_eq!(out_r.to_bits(), in_r.to_bits(), "R not bit-dry at i={i}");
        }

        // Negative amount must also stay 100% bit-dry
        amb.amount = -0.25;
        let (out_l, out_r) = amb.process_stereo(0.375, -0.625);
        assert_eq!(out_l.to_bits(), 0.375_f64.to_bits());
        assert_eq!(out_r.to_bits(), (-0.625_f64).to_bits());
    }

    #[test]
    fn studio_booth_early_reflections_dominate_at_moderate_room() {
        let fs = 48_000.0;
        let mut amb = StageAmbience::new(fs);
        amb.amount = 0.22;
        amb.room_size = 0.85;
        amb.source_distance = 0.25;
        amb.mic_spread = 0.80;
        amb.update();

        let n = (fs * 0.35) as usize;
        let mut out_l = vec![0.0; n];
        let mut out_r = vec![0.0; n];
        for i in 0..n {
            let imp = if i == 0 { 1.0 } else { 0.0 };
            let (l, r) = amb.process_stereo(imp, imp);
            out_l[i] = l;
            out_r[i] = r;
        }

        // Studio booth early-reflection window: 2.5 ms .. 32 ms
        let er0 = (fs * 0.0025) as usize;
        let er1 = (fs * 0.032) as usize;
        // Late FDN tail window: 80 ms .. 300 ms
        let late0 = (fs * 0.080) as usize;
        let late1 = (fs * 0.300) as usize;

        let er_energy: f64 = out_l[er0..er1]
            .iter()
            .zip(&out_r[er0..er1])
            .map(|(l, r)| 0.5 * (l * l + r * r))
            .sum();
        let late_energy: f64 = out_l[late0..late1]
            .iter()
            .zip(&out_r[late0..late1])
            .map(|(l, r)| 0.5 * (l * l + r * r))
            .sum();

        assert!(
            er_energy > 0.004,
            "expected audible studio booth ER energy at room=0.22, got {er_energy:.6}"
        );
        assert!(
            er_energy > late_energy * 2.5,
            "expected booth ER ({er_energy:.6}) to lead late FDN tail ({late_energy:.6}) at room=0.22"
        );

        // Verify L/R decorrelation in the 3..28 ms studio booth window
        let dot: f64 = out_l[er0..er1]
            .iter()
            .zip(&out_r[er0..er1])
            .map(|(l, r)| l * r)
            .sum();
        let norm_l: f64 = out_l[er0..er1].iter().map(|v| v * v).sum::<f64>().sqrt();
        let norm_r: f64 = out_r[er0..er1].iter().map(|v| v * v).sum::<f64>().sqrt();
        let corr = (dot / (norm_l * norm_r).max(1e-12)).abs();
        assert!(
            corr < 0.65,
            "expected decorrelated stereo booth reflections, got |corr|={corr:.3}"
        );
    }

    #[test]
    fn studio_booth_taps_have_warm_wood_absorption() {
        let fs = 48_000.0;
        let mut amb = StageAmbience::new(fs);
        amb.amount = 0.25;
        amb.room_size = 0.80;
        amb.source_distance = 0.20;
        amb.update();

        let n = (fs * 0.035) as usize;
        let mut buf = vec![0.0; n];
        for i in 0..n {
            let imp = if i == 0 { 1.0 } else { 0.0 };
            let (l, r) = amb.process_stereo(imp, imp);
            buf[i] = 0.5 * (l + r);
        }

        // Inspect DFT magnitude of the 2.5..30 ms early-reflection segment at 800 Hz vs 10 kHz
        let er0 = (fs * 0.0025) as usize;
        let er1 = (fs * 0.030) as usize;
        let mag_at = |freq_hz: f64| -> f64 {
            let mut re = 0.0;
            let mut im = 0.0;
            for (k, &s) in buf[er0..er1].iter().enumerate() {
                let ph = TWO_PI * freq_hz * (k as f64) / fs;
                re += s * ph.cos();
                im -= s * ph.sin();
            }
            (re * re + im * im).sqrt()
        };

        let low_mid = (mag_at(500.0) + mag_at(800.0) + mag_at(1200.0)) / 3.0;
        let high_air = (mag_at(8500.0) + mag_at(10_500.0) + mag_at(12_500.0)) / 3.0;
        assert!(
            low_mid > high_air * 1.4,
            "expected 4.5 kHz wood-absorption warmth (low_mid={low_mid:.5}, high={high_air:.5})"
        );
    }

    #[test]
    fn amount_scales_smoothly_and_is_stable() {
        let fs = 48_000.0;
        let amounts = [0.0, 0.05, 0.12, 0.25, 0.35, 0.60, 1.0];
        let er0 = (fs * 0.0025) as usize;
        let er1 = (fs * 0.032) as usize;
        let mut prev_er = -1.0;

        for &amt in &amounts {
            let mut amb = StageAmbience::new(fs);
            amb.amount = amt;
            amb.update();
            let mut er_e = 0.0;
            let mut late_peak = 0.0_f64;
            for i in 0..24_000 {
                let imp = if i == 0 { 1.0 } else { 0.0 };
                let (l, r) = amb.process_stereo(imp, imp);
                assert!(l.is_finite() && r.is_finite(), "non-finite output at amt={amt}");
                if i >= er0 && i < er1 {
                    er_e += 0.5 * (l * l + r * r);
                }
                if i >= 20_000 {
                    late_peak = late_peak.max(l.abs()).max(r.abs());
                }
            }
            assert!(
                er_e >= prev_er - 1e-12,
                "expected monotonic ER energy across amount sweep: amt={amt}, er_e={er_e}, prev={prev_er}"
            );
            assert!(
                late_peak < 0.25,
                "expected decaying FDN tail at amt={amt}, got late_peak={late_peak}"
            );
            prev_er = er_e;
        }
    }

    #[test]
    fn amount_zero_mono_preserves_unity_lr_correlation() {
        let fs = 48_000.0;
        let mut amb = StageAmbience::new(fs);
        amb.amount = 0.0;
        amb.source_angle = 0.7;
        amb.mic_spread = 1.0;
        amb.update();

        let mut dot = 0.0;
        let mut e_l = 0.0;
        let mut e_r = 0.0;
        for i in 0..4096 {
            let s = ((i as f64) * 0.041).sin() * 0.6;
            let (l, r) = amb.process_stereo(s, s);
            dot += l * r;
            e_l += l * l;
            e_r += r * r;
        }
        let corr = dot / (e_l * e_r).sqrt().max(1e-12);
        assert!((corr - 1.0).abs() < 1e-12, "expected lr_corr=1.0 for dry mono, got {corr}");
        assert_eq!(amb.last_room_pressure(), 0.0);
    }

    #[test]
    fn extended_room_size_reaches_long_hall_rt60_stably() {
        let fs = 48_000.0;
        let mut amb = StageAmbience::new(fs);
        amb.amount = 1.0;
        amb.room_size = 1.5;
        amb.damping = 0.52;
        amb.update();

        // Excite with a short 1 kHz tone burst so we measure midband RT60 accurately
        let n = (fs * 3.0) as usize;
        let burst = (fs * 0.020) as usize;
        let mut energy = vec![0.0; n];
        for i in 0..n {
            let inp = if i < burst {
                let w = 0.5 - 0.5 * (TWO_PI * i as f64 / burst as f64).cos();
                w * (TWO_PI * 1000.0 * i as f64 / fs).sin()
            } else {
                0.0
            };
            let (l, r) = amb.process_stereo(inp, inp);
            assert!(l.is_finite() && r.is_finite(), "non-finite output at i={i}");
            energy[i] = 0.5 * (l * l + r * r);
        }

        // Compare late-tail RMS in [0.25s..0.45s] vs [1.75s..1.95s] (delta_t = 1.5 s)
        let mean_e = |t0: f64, t1: f64| -> f64 {
            let a = (fs * t0) as usize;
            let b = (fs * t1) as usize;
            energy[a..b].iter().sum::<f64>() / (b - a) as f64
        };
        let e1 = mean_e(0.25, 0.45);
        let e2 = mean_e(1.75, 1.95);
        assert!(e1 > e2 && e2 > 1e-10, "expected clean decaying tail: e1={e1}, e2={e2}");
        let drop_db = 10.0 * (e1 / e2).log10();
        let rt60_est = 60.0 * 1.5 / drop_db;
        assert!(
            (3.6..=5.0).contains(&rt60_est),
            "expected extended hall RT60 near ~4.2 s at room_size=1.5, got {rt60_est:.2} s"
        );

        // Sustained excitation at room_size=1.5 must stay finite and non-clipping
        let mut amb2 = StageAmbience::new(fs);
        amb2.amount = 1.0;
        amb2.room_size = 1.5;
        amb2.damping = 0.35;
        amb2.update();
        let mut peak = 0.0_f64;
        for i in 0..(fs * 2.0) as usize {
            let s = 0.5 * (TWO_PI * 440.0 * i as f64 / fs).sin();
            let (l, r) = amb2.process_stereo(s, s);
            assert!(l.is_finite() && r.is_finite());
            peak = peak.max(l.abs()).max(r.abs());
        }
        assert!(peak < 1.5, "expected bounded non-clipping hall buildup, got peak={peak:.3}");
    }

    #[test]
    fn long_room_preserves_lf_rt60_longer_than_hf_air_absorption() {
        let fs = 48_000.0;
        let measure_rt60 = |freq_hz: f64, t1: (f64, f64), t2: (f64, f64)| -> f64 {
            let mut amb = StageAmbience::new(fs);
            amb.amount = 0.72;
            amb.room_size = 1.32;
            amb.damping = 0.52;
            amb.source_distance = 0.35;
            amb.update();

            // Silence in -> exact zero out (strictly passive, zero self-noise)
            for _ in 0..64 {
                let (sl, sr) = amb.process_stereo(0.0, 0.0);
                assert_eq!(sl, 0.0);
                assert_eq!(sr, 0.0);
            }

            let n = (fs * (t2.1 + 0.1)) as usize;
            let burst = (fs * 0.035) as usize;
            let mut energy = vec![0.0; n];
            for i in 0..n {
                let inp = if i < burst {
                    let w = 0.5 - 0.5 * (TWO_PI * i as f64 / burst as f64).cos();
                    w * (TWO_PI * freq_hz * i as f64 / fs).sin()
                } else {
                    0.0
                };
                let (l, r) = amb.process_stereo(inp, inp);
                assert!(l.is_finite() && r.is_finite(), "non-finite output at {freq_hz} Hz, i={i}");
                energy[i] = 0.5 * (l * l + r * r);
            }
            let mean_e = |a_s: f64, b_s: f64| -> f64 {
                let a = (fs * a_s) as usize;
                let b = (fs * b_s) as usize;
                energy[a..b].iter().sum::<f64>() / (b - a) as f64
            };
            let e1 = mean_e(t1.0, t1.1);
            let e2 = mean_e(t2.0, t2.1);
            assert!(
                e1 > e2 && e2 > 1e-12,
                "expected clean decay at {freq_hz} Hz: e1={e1:.3e}, e2={e2:.3e}"
            );
            let dt = (t2.0 + t2.1) * 0.5 - (t1.0 + t1.1) * 0.5;
            let drop_db = 10.0 * (e1 / e2).log10();
            60.0 * dt / drop_db
        };

        // Low-frequency long-wavelength propagation (160 Hz, within 100..250 Hz)
        let rt60_lf = measure_rt60(160.0, (0.25, 0.45), (1.45, 1.65));
        // High-frequency ISO air-absorbed decay (5500 Hz, > 4 kHz)
        let rt60_hf = measure_rt60(5500.0, (0.15, 0.28), (0.65, 0.78));

        assert!(
            rt60_lf > 3.2 && rt60_lf < 6.0,
            "expected long outdoor/hall LF RT60 at room=0.72, got {rt60_lf:.2} s"
        );
        assert!(
            rt60_lf > rt60_hf * 2.0,
            "expected LF RT60 ({rt60_lf:.2} s) >> HF air-absorbed RT60 ({rt60_hf:.2} s)"
        );
    }

    #[test]
    fn moderate_studio_room_delivers_warm_booth_without_comb_cancellation_or_runaway() {
        let fs = 48_000.0;
        let probe_rms_db = |freq_hz: f64| -> (f64, f64) {
            let mut amb = StageAmbience::new(fs);
            amb.amount = 0.35;
            amb.room_size = 0.85;
            amb.damping = 0.52;
            amb.source_distance = 0.25;
            amb.mic_spread = 0.70;
            amb.update();

            let n = (fs * 0.45) as usize;
            let settle = (fs * 0.15) as usize;
            let mut sum_sq = 0.0;
            let mut in_sq = 0.0;
            let mut peak = 0.0_f64;
            for i in 0..n {
                let s = 0.4 * (TWO_PI * freq_hz * i as f64 / fs).sin();
                let (l, r) = amb.process_stereo(s, s);
                assert!(l.is_finite() && r.is_finite());
                peak = peak.max(l.abs()).max(r.abs());
                if i >= settle {
                    sum_sq += 0.5 * (l * l + r * r);
                    in_sq += s * s;
                }
            }
            let gain_db = 10.0 * (sum_sq / in_sq.max(1e-18)).log10();
            (gain_db, peak)
        };

        let (db_100, peak_100) = probe_rms_db(100.0);
        let (db_1000, peak_1000) = probe_rms_db(1000.0);
        assert!(
            db_100 > db_1000 + 0.4 && db_100 < db_1000 + 4.0,
            "expected gentle cardioid mic-proximity warmth at 100 Hz vs 1 kHz: 100Hz={db_100:.2} dB, 1kHz={db_1000:.2} dB"
        );
        assert!(
            peak_100 < 1.35 && peak_1000 < 1.35,
            "expected bounded studio booth gain (no runaway): peak_100={peak_100:.3}, peak_1000={peak_1000:.3}"
        );

        // Sweep studio fundamental/formant band: no severe comb-filter cancellation notches
        for &f in &[110.0, 165.0, 220.0, 330.0, 440.0, 660.0, 880.0, 1320.0, 1980.0] {
            let (g_db, pk) = probe_rms_db(f);
            assert!(
                (-4.5..=4.5).contains(&g_db),
                "unexpected comb notch or resonance at {f} Hz in studio booth (room=0.35): {g_db:.2} dB"
            );
            assert!(pk < 1.35, "runaway peak {pk:.3} at {f} Hz in studio booth");
        }
    }

    #[test]
    fn householder16_is_strictly_orthonormal_and_diffusive() {
        let mut x = [0.0; N_FDN];
        for i in 0..N_FDN {
            x[i] = ((i as f64 + 1.0) * 1.13).sin();
        }
        let norm_in: f64 = x.iter().map(|v| v * v).sum();
        let y = householder16(x);
        let norm_out: f64 = y.iter().map(|v| v * v).sum();
        assert!(
            (norm_in - norm_out).abs() < 1e-12,
            "householder16 must preserve L2 norm: in={norm_in}, out={norm_out}"
        );
        // Unit impulse on channel 0 must diffuse into all 16 channels without self-loop lock
        let mut imp = [0.0; N_FDN];
        imp[0] = 1.0;
        let out = householder16(imp);
        assert!(
            (out[1] - 0.875).abs() < 1e-12,
            "expected cyclic forward scatter onto ch 1, got {}",
            out[1]
        );
        for i in 0..N_FDN {
            if i != 1 {
                assert!(
                    (out[i] + 0.125).abs() < 1e-12,
                    "expected uniform -0.125 scatter on ch {i}, got {}",
                    out[i]
                );
            }
        }
    }

    #[test]
    fn space_floor_is_bit_dry_when_off_or_anechoic_and_bounded_when_enabled() {
        let fs = 48_000.0;
        // 1. Default StageAmbience (space_floor_level == 0.0) stays strictly zero-input passive
        let mut amb = StageAmbience::new(fs);
        amb.amount = 0.72;
        amb.update();
        for _ in 0..1024 {
            assert_eq!(amb.process_stereo(0.0, 0.0), (0.0, 0.0));
        }

        // 2. Even with space_floor_level = 1.0, anechoic amount <= 0.05 stays exact zero
        amb.set_space_floor_auto(1.0);
        amb.amount = 0.0;
        amb.update();
        for i in 0..512 {
            let s = ((i as f64) * 0.029).sin() * 0.4;
            let (l, r) = amb.process_stereo(s, s);
            assert_eq!(l.to_bits(), s.to_bits());
            assert_eq!(r.to_bits(), s.to_bits());
        }
        amb.amount = 0.04;
        amb.update();
        for _ in 0..256 {
            let (l, r) = amb.process_stereo(0.0, 0.0);
            assert_eq!(l, 0.0);
            assert_eq!(r, 0.0);
        }

        // 3. At outdoor room >= 0.65 with space_floor enabled, outputs bounded < -46 dBFS stereo air
        let mut out_amb = StageAmbience::new(fs);
        out_amb.amount = 0.72;
        out_amb.room_size = 1.25;
        out_amb.set_space_floor_auto(1.0);
        out_amb.update();
        // Warm up 200 ms fade-in
        for _ in 0..9600 {
            let _ = out_amb.process_stereo(0.0, 0.0);
        }
        let n = 24_000;
        let mut sq_l = 0.0;
        let mut sq_r = 0.0;
        for _ in 0..n {
            let (l, r) = out_amb.process_stereo(0.0, 0.0);
            assert!(l.is_finite() && r.is_finite());
            sq_l += l * l;
            sq_r += r * r;
        }
        let dbfs_l = 10.0 * (sq_l / n as f64).max(1e-18).log10();
        let dbfs_r = 10.0 * (sq_r / n as f64).max(1e-18).log10();
        assert!(
            dbfs_l < -46.0 && dbfs_r < -46.0,
            "space_floor exceeded -46 dBFS ceiling: L={dbfs_l:.2}, R={dbfs_r:.2}"
        );
        assert!(
            dbfs_l > -75.0 && dbfs_r > -75.0,
            "space_floor unexpectedly silent at room=0.72: L={dbfs_l:.2}, R={dbfs_r:.2}"
        );
    }
}
