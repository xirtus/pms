//! Studio Booth 6-Wall Unitary SDN Early Core + Stage Early Reflections +
//! 16-channel Coupled-Volume `DiffGFDN-16` Late Tail + Regime-Aware Stereo
//! Polarity Control + Cardioid/Condenser `MicCapsuleFilter` + wired
//! `AcousticSpaceFloor` modelling a close-mic'd wooden studio booth
//! transitioning smoothly into a warm wooden concert hall and wide open-air
//! outdoor monument field.

use crate::dsp::{Biquad, DelayLine, OnePole, TWO_PI};
use crate::non_note::{AcousticSpaceFloor, SpaceFloorProfile};

const N_FDN: usize = 16;
const N_GROUP: usize = 8;
const N_BOOTH_ER: usize = 10;
const N_SDN_WALLS: usize = 6;
const N_SDN_LINKS: usize = 30;

// 16 mutually coprime base delay lengths in ms (mean = 53.95 ms), partitioned into:
// - Group 1 (0..8, 19.3..49.1 ms): local wooden studio booth / stage shell
// - Group 2 (8..16, 53.7..96.7 ms): coupled concert hall / open-air monument field
const FDN_BASE_MS: [f64; N_FDN] = [
    19.3, 23.1, 27.7, 31.3, 35.9, 40.7, 44.3, 49.1,
    53.7, 58.9, 64.1, 70.3, 76.1, 82.7, 89.3, 96.7,
];

// 30 directed inter-wall delay lengths (ms) for the 6-wall unitary SDN early core
// (6 walls: 0=Left, 1=Right, 2=Front, 3=Back, 4=Floor, 5=Ceiling; 5 outgoing links each).
// Coprime, mutually incommensurate lengths (3.7..17.9 ms) prevent flutter echoes.
const SDN_LINK_MS: [f64; N_SDN_LINKS] = [
    // From wall 0 (Left) -> 1, 2, 3, 4, 5
    12.7, 7.3, 9.1, 5.9, 6.7,
    // From wall 1 (Right) -> 0, 2, 3, 4, 5
    13.1, 7.9, 8.9, 6.1, 7.1,
    // From wall 2 (Front) -> 0, 1, 3, 4, 5
    7.6, 8.3, 15.7, 6.4, 7.4,
    // From wall 3 (Back) -> 0, 1, 2, 4, 5
    9.4, 9.7, 16.3, 6.8, 8.1,
    // From wall 4 (Floor) -> 0, 1, 2, 3, 5
    5.3, 5.8, 6.2, 6.9, 9.3,
    // From wall 5 (Ceiling) -> 0, 1, 2, 3, 4
    6.5, 7.2, 7.7, 8.6, 9.8,
];

// Givens rotation angles (rad) per wall (Mezza et al. DAFx25) breaking rectangular symmetry
// while keeping each 5x5 wall scattering matrix strictly orthogonal (S_k^T S_k = I_5).
const SDN_WALL_ANGLES: [f64; N_SDN_WALLS] = [0.37, 0.71, 1.09, 1.43, 1.81, 2.19];

/// Zero-allocation 6-wall Givens-rotated unitary Scattering Delay Network (SDN)
/// early-reflection core (De Sena et al. 2015; Mezza et al. DAFx25).
struct Sdn6Core {
    links: [DelayLine; N_SDN_LINKS],
    wall_lps: [OnePole; N_SDN_WALLS],
    cos_a: [f64; N_SDN_WALLS],
    sin_a: [f64; N_SDN_WALLS],
    cos_b: [f64; N_SDN_WALLS],
    sin_b: [f64; N_SDN_WALLS],
    wall_gains: [f64; N_SDN_WALLS],
}

impl Sdn6Core {
    fn new(fs: f64) -> Self {
        let max_sdn = (fs * 0.032) as usize + 12;
        let links = std::array::from_fn(|_| DelayLine::new(max_sdn));
        let mut wall_lps = [OnePole::new(); N_SDN_WALLS];
        for (k, lp) in wall_lps.iter_mut().enumerate() {
            // Floor/ceiling slightly more damped to avoid 200-400 Hz booth boxiness
            let fc = if k >= 4 { 3200.0 } else { BOOTH_WOOD_LP_HZ };
            lp.set_cutoff(fs, fc);
        }
        let mut cos_a = [1.0; N_SDN_WALLS];
        let mut sin_a = [0.0; N_SDN_WALLS];
        let mut cos_b = [1.0; N_SDN_WALLS];
        let mut sin_b = [0.0; N_SDN_WALLS];
        for k in 0..N_SDN_WALLS {
            let a = SDN_WALL_ANGLES[k];
            let b = SDN_WALL_ANGLES[k] * 0.618_033_988_7;
            cos_a[k] = a.cos();
            sin_a[k] = a.sin();
            cos_b[k] = b.cos();
            sin_b[k] = b.sin();
        }
        Self {
            links,
            wall_lps,
            cos_a,
            sin_a,
            cos_b,
            sin_b,
            wall_gains: [0.44, 0.44, 0.40, 0.40, 0.34, 0.34],
        }
    }

    #[inline]
    fn update(&mut self, fs: f64, damp: f64, open_blend: f64) {
        let wall_fc = (4200.0 - 1500.0 * damp - 800.0 * open_blend).clamp(1800.0, 4200.0);
        let floor_fc = (wall_fc * 0.72).clamp(1400.0, 3200.0);
        for k in 0..N_SDN_WALLS {
            self.wall_lps[k].set_cutoff(fs, if k >= 4 { floor_fc } else { wall_fc });
        }
        // Strictly passive wall reflection coefficients (< 0.55) so SDN energy decays cleanly
        let g_side = (0.46 - 0.10 * damp - 0.06 * open_blend).clamp(0.24, 0.48);
        let g_fb = (g_side * 0.92).clamp(0.22, 0.44);
        let g_vc = (g_side * 0.78).clamp(0.18, 0.38);
        self.wall_gains = [g_side, g_side, g_fb, g_fb, g_vc, g_vc];
    }

    #[inline]
    fn process_stereo(
        &mut self,
        fs: f64,
        in_l: f64,
        in_r: f64,
        scale: f64,
        ang: f64,
    ) -> (f64, f64) {
        let mono = 0.5 * (in_l + in_r);
        let g_ang_l = (1.0 - 0.22 * ang).clamp(0.55, 1.35);
        let g_ang_r = (1.0 + 0.22 * ang).clamp(0.55, 1.35);
        // Source injection per wall (Left, Right, Front, Back, Floor, Ceiling):
        // coherent positive wall pressure preserves warm wooden low-mid body without DC comb cancel.
        let src = [
            in_l * 0.38 * g_ang_l,
            in_r * 0.38 * g_ang_r,
            mono * 0.26,
            mono * 0.22,
            mono * 0.20,
            mono * 0.18,
        ];

        // Read all 5 incoming links for each wall k (from j != k -> k)
        let mut incoming = [[0.0; 5]; N_SDN_WALLS];
        for j in 0..N_SDN_WALLS {
            let mut slot_out = 0usize;
            for k in 0..N_SDN_WALLS {
                if j == k {
                    continue;
                }
                let link_idx = j * 5 + slot_out;
                slot_out += 1;
                let d_samp = (SDN_LINK_MS[link_idx] * scale * 0.001 * fs).max(2.0);
                let val = self.links[link_idx].read_linear(d_samp);
                // Slot index in wall k's incoming array for sender j
                let slot_in = if j < k { j } else { j - 1 };
                incoming[k][slot_in] = val;
            }
        }

        // Scatter at each wall via Givens-rotated unitary 5x5 Householder matrix + absorption
        let mut wall_pressure = [0.0; N_SDN_WALLS];
        for k in 0..N_SDN_WALLS {
            let scattered = sdn5_unitary_scatter(
                incoming[k],
                self.cos_a[k],
                self.sin_a[k],
                self.cos_b[k],
                self.sin_b[k],
            );
            let g_w = self.wall_gains[k];
            // Wall pressure readout before writing back into outgoing links
            let sum_in = incoming[k][0]
                + incoming[k][1]
                + incoming[k][2]
                + incoming[k][3]
                + incoming[k][4];
            wall_pressure[k] = self.wall_lps[k].process(sum_in * 0.40);
            for slot_out in 0..5 {
                let link_idx = k * 5 + slot_out;
                self.links[link_idx].write(scattered[slot_out] * g_w + src[k]);
            }
        }

        // Stereo mic readout from the 6 walls (Left/Right dominance + decorrelated F/B/Fl/Ceil)
        let out_l = (0.48 * wall_pressure[0]
            + 0.14 * wall_pressure[1]
            + 0.24 * wall_pressure[2]
            - 0.20 * wall_pressure[3]
            + 0.18 * wall_pressure[4]
            - 0.16 * wall_pressure[5])
            * g_ang_l;
        let out_r = (0.14 * wall_pressure[0]
            + 0.48 * wall_pressure[1]
            - 0.22 * wall_pressure[2]
            + 0.22 * wall_pressure[3]
            + 0.16 * wall_pressure[4]
            + 0.18 * wall_pressure[5])
            * g_ang_r;
        (out_l, out_r)
    }
}

/// Strictly orthogonal 5x5 Givens-rotated Householder wall scattering matrix:
/// `S = Q * ((2/5) * u * u^T - I_5) * Q^T`, satisfying `S^T * S = I_5` to machine precision.
#[inline]
fn sdn5_unitary_scatter(x: [f64; 5], ca: f64, sa: f64, cb: f64, sb: f64) -> [f64; 5] {
    // Apply Q^T on pairs (0,1) and (2,3)
    let r0 = ca * x[0] + sa * x[1];
    let r1 = -sa * x[0] + ca * x[1];
    let r2 = cb * x[2] + sb * x[3];
    let r3 = -sb * x[2] + cb * x[3];
    let r4 = x[4];

    // Standard 5-port SDN Householder reflection: y = (2/5) * sum(r) - r
    let s = 0.4 * (r0 + r1 + r2 + r3 + r4);
    let h0 = s - r0;
    let h1 = s - r1;
    let h2 = s - r2;
    let h3 = s - r3;
    let h4 = s - r4;

    // Apply Q on pairs (0,1) and (2,3)
    [
        ca * h0 - sa * h1,
        sa * h0 + ca * h1,
        cb * h2 - sb * h3,
        sb * h2 + cb * h3,
        h4,
    ]
}

/// Strictly unit-magnitude 1st-order allpass filter `H(z) = (a + z^-1) / (1 + a * z^-1)`.
/// Preserves exact per-channel power spectrum (`|H(e^jw)| == 1.0` at all frequencies) while
/// modelling inter-channel phase dispersion of a spaced outdoor stereo microphone pair.
struct UnitAllpass1 {
    a: f64,
    x1: f64,
    y1: f64,
}

impl UnitAllpass1 {
    #[inline]
    fn new() -> Self {
        Self {
            a: 1.0,
            x1: 0.0,
            y1: 0.0,
        }
    }

    /// Set phase-crossover frequency `fc_hz`. Pass `fc_hz <= 0.0` for bit-exact identity (`a = 1.0`).
    #[inline]
    fn set_freq(&mut self, fs: f64, fc_hz: f64) {
        if fc_hz <= 0.0 {
            self.a = 1.0;
        } else {
            let t = (std::f64::consts::PI * fc_hz.clamp(40.0, fs * 0.48) / fs).tan();
            self.a = ((t - 1.0) / (t + 1.0)).clamp(-0.995, 0.999);
        }
    }

    #[inline]
    fn process(&mut self, x: f64) -> f64 {
        if self.a >= 0.999_999 {
            self.x1 = x;
            self.y1 = x;
            return x;
        }
        let y = self.a * x + self.x1 - self.a * self.y1;
        self.x1 = x;
        self.y1 = y;
        y
    }
}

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
        prox_hi_l.set_cutoff(fs, 120.0);
        prox_hi_r.set_cutoff(fs, 120.0);

        let mut prox_lo_l = OnePole::new();
        let mut prox_lo_r = OnePole::new();
        prox_lo_l.set_cutoff(fs, 38.0);
        prox_lo_r.set_cutoff(fs, 38.0);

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
        // Cardioid proximity low-shelf warmth (70..220 Hz, zero DC):
        // engages smoothly even at low studio room (0.02..0.25) and tapers at far distance / open air.
        let prox_env = smoothstep(0.0, 0.035, amt) * (1.0 - 0.35 * open_blend);
        self.prox_gain = (0.60 * prox_env * (1.0 - 0.65 * dist)).clamp(0.0, 0.60);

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

// Near-field Haas-zone precedence bounce (1.3 .. 6.7 ms: player chest, music stand, near floor).
// Co-planar mono-coherent polarity adds 3D acoustic mass and fullness without stereo comb or L/R loss.
const NEAR_FIELD_TAPS: [(f64, f64); 4] = [
    (1.3, 0.28),
    (2.4, 0.22),
    (4.1, 0.18),
    (6.7, 0.14),
];

/// Strictly passive 2-stage allpass diffuse acoustic cloud (4..18 ms, 180..2200 Hz)
/// filling sterile inter-harmonic gaps at low room settings without audible late tail.
struct NearFieldCloud {
    ap1: DelayLine,
    ap2: DelayLine,
    d1: f64,
    d2: f64,
    hp: OnePole,
    lp: OnePole,
}

impl NearFieldCloud {
    fn new(fs: f64) -> Self {
        let mut hp = OnePole::new();
        hp.set_cutoff(fs, 180.0);
        let mut lp = OnePole::new();
        lp.set_cutoff(fs, 2200.0);
        Self {
            ap1: DelayLine::new((fs * 0.012) as usize + 8),
            ap2: DelayLine::new((fs * 0.020) as usize + 8),
            d1: (0.0047 * fs).max(4.0),
            d2: (0.0113 * fs).max(8.0),
            hp,
            lp,
        }
    }

    #[inline]
    fn process(&mut self, x: f64) -> f64 {
        // 2-stage unit-magnitude Schroeder allpass (g = 0.52) -> passive 4..18 ms diffuse bed
        const G: f64 = 0.52;
        let v1 = self.ap1.read_linear(self.d1);
        let w1 = x + G * v1;
        self.ap1.write(w1);
        let y1 = v1 - G * w1;

        let v2 = self.ap2.read_linear(self.d2);
        let w2 = y1 + G * v2;
        self.ap2.write(w2);
        let y2 = v2 - G * w2;

        let bp = self.lp.process(y2 - self.hp.process(y2));
        bp
    }
}

/// Strictly passive directional room-feed tilt modelling off-axis acoustic radiation:
/// real brass bells beam `> 2 kHz` on-axis while radiating `< 1.2 kHz` omnidirectionally,
/// and bowed strings radiate warm body energy omnidirectionally while HF rosin is directional.
/// Applies a gentle 1-pole HF air-absorption pre-filter on the wet room send plus a
/// mono-coherent `180–900 Hz` omnidirectional body bloom before the 6-wall SDN and `DiffGFDN-16`.
struct RoomFeedTilt {
    hf_lp_l: OnePole,
    hf_lp_r: OnePole,
    body_lp: OnePole,
    body_hp: OnePole,
    body_bloom: f64,
    norm: f64,
}

impl RoomFeedTilt {
    fn new(fs: f64) -> Self {
        let mut hf_lp_l = OnePole::new();
        let mut hf_lp_r = OnePole::new();
        hf_lp_l.set_cutoff(fs, 4400.0);
        hf_lp_r.set_cutoff(fs, 4400.0);

        let mut body_lp = OnePole::new();
        let mut body_hp = OnePole::new();
        body_lp.set_cutoff(fs, 900.0);
        body_hp.set_cutoff(fs, 180.0);

        Self {
            hf_lp_l,
            hf_lp_r,
            body_lp,
            body_hp,
            body_bloom: 0.0,
            norm: 1.0,
        }
    }

    #[inline]
    fn update(&mut self, fs: f64, amt: f64, damp: f64, open_blend: f64) {
        let hf_fc = (5200.0 - 1400.0 * damp - 1100.0 * open_blend).clamp(2400.0, 5200.0);
        self.hf_lp_l.set_cutoff(fs, hf_fc);
        self.hf_lp_r.set_cutoff(fs, hf_fc);

        let amt_env = smoothstep(0.02, 0.25, amt);
        self.body_bloom = (0.18 + 0.10 * open_blend) * amt_env;
        self.norm = 1.0 / (1.0 + 0.18 * self.body_bloom);
    }

    #[inline]
    fn process_stereo(&mut self, in_l: f64, in_r: f64) -> (f64, f64) {
        let hf_l = self.hf_lp_l.process(in_l);
        let hf_r = self.hf_lp_r.process(in_r);
        let mono = 0.5 * (in_l + in_r);
        let body = self.body_lp.process(mono) - self.body_hp.process(mono);
        let bloom = body * self.body_bloom;
        ((hf_l + bloom) * self.norm, (hf_r + bloom) * self.norm)
    }
}

/// Calibrated acoustic stage / room profiles for [`StageAmbience::set_stage_preset`].
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AcousticStagePreset {
    /// Tight, warm close-mic'd wooden studio booth (high clarity, intimate early reflections).
    StudioBooth,
    /// Warm wooden recital chamber / small concert hall (balanced ER + luminous mid-length tail).
    RecitalWood,
    /// Reverberant stone chapel / cathedral space (long warm decay, soft air-absorbed highs).
    StoneChapel,
    /// Lush scoring stage (wide stereo depth, controlled low-mid bloom, mono-downmix safe).
    ScoringStage,
}

pub struct StageAmbience {
    fs: f64,
    er_l: DelayLine,
    er_r: DelayLine,
    nf_lp_l: OnePole,
    nf_lp_r: OnePole,
    nf_cloud: NearFieldCloud,
    room_tilt: RoomFeedTilt,
    sdn6: Sdn6Core,
    booth_lp_l: OnePole,
    booth_lp_r: OnePole,
    mic_capsule: MicCapsuleFilter,
    outdoor_ap_r: UnitAllpass1,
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
    wide_outdoor: f64,
    aperture_theta: f64,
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

        let mut nf_lp_l = OnePole::new();
        let mut nf_lp_r = OnePole::new();
        nf_lp_l.set_cutoff(fs, 2100.0);
        nf_lp_r.set_cutoff(fs, 2100.0);

        let mut s = Self {
            fs,
            er_l: DelayLine::new(max_er),
            er_r: DelayLine::new(max_er),
            nf_lp_l,
            nf_lp_r,
            nf_cloud: NearFieldCloud::new(fs),
            room_tilt: RoomFeedTilt::new(fs),
            sdn6: Sdn6Core::new(fs),
            booth_lp_l: OnePole::new(),
            booth_lp_r: OnePole::new(),
            mic_capsule: MicCapsuleFilter::new(fs),
            outdoor_ap_r: UnitAllpass1::new(),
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
            wide_outdoor: 0.0,
            aperture_theta: 0.32,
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

    /// Apply one of the 4 calibrated acoustic stage profiles (`StudioBooth`, `RecitalWood`,
    /// `StoneChapel`, `ScoringStage`). All presets keep `wide_outdoor == 0.0` so stereo
    /// decorrelation remains rich while guaranteeing zero mono-downmix phase cancellation.
    pub fn set_stage_preset(&mut self, preset: AcousticStagePreset) {
        match preset {
            AcousticStagePreset::StudioBooth => {
                self.amount = 0.24;
                self.room_size = 0.65;
                self.damping = 0.58;
                self.source_distance = 0.18;
                self.mic_spread = 0.78;
            }
            AcousticStagePreset::RecitalWood => {
                self.amount = 0.44;
                self.room_size = 0.92;
                self.damping = 0.48;
                self.source_distance = 0.30;
                self.mic_spread = 0.88;
            }
            AcousticStagePreset::StoneChapel => {
                self.amount = 0.68;
                self.room_size = 1.38;
                self.damping = 0.36;
                self.source_distance = 0.46;
                self.mic_spread = 1.00;
            }
            AcousticStagePreset::ScoringStage => {
                self.amount = 0.56;
                self.room_size = 1.15;
                self.damping = 0.52;
                self.source_distance = 0.34;
                self.mic_spread = 1.00;
            }
        }
        self.update();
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
        //   amt in 0.05..0.45: Studio Booth (6-wall unitary SDN + wooden ERs + cardioid proximity)
        //   amt in 0.55..1.00: Large Hall / Open-Air Monument Field (coupled DiffGFDN-16 + anti-correlated outdoor stereo)
        let open_blend = smoothstep(0.45, 0.85, amt);
        self.open_blend = open_blend;
        let wide_outdoor = smoothstep(0.55, 0.78, amt) * (1.0 - smoothstep(0.85, 1.00, self.mic_spread.clamp(0.0, 1.25)));
        self.wide_outdoor = wide_outdoor;
        // Coupled-volume DiffGFDN-16 orthogonal aperture coupling angle:
        // tighter in studio booth (distinct double-slope EDC), wider in open hall/outdoor.
        self.aperture_theta = 0.30 + 0.48 * open_blend;

        // Update directional room-feed tilt (HF air-absorption pre-filter + 180-900 Hz body bloom)
        self.room_tilt.update(self.fs, amt, damp, open_blend);

        // Update 6-wall unitary SDN early core wall absorption
        self.sdn6.update(self.fs, damp, open_blend);

        // Unit-magnitude spaced-mic outdoor phase dispersion (bit-identity when wide_outdoor == 0).
        // As wide_outdoor -> 1 (amt >= 0.65), sweeps crossover smoothly down to ~440 Hz so the
        // outdoor monument stereo field develops physically authentic anti-correlated lr_corr (~ -0.48)
        // with exact unit-magnitude per-channel power preservation.
        if wide_outdoor <= 1e-6 {
            self.outdoor_ap_r.set_freq(self.fs, 0.0);
        } else {
            let log_fc = (18_000.0_f64).ln() * (1.0 - wide_outdoor) + (440.0_f64).ln() * wide_outdoor;
            self.outdoor_ap_r.set_freq(self.fs, log_fc.exp());
        }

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
        let regime_scale = 0.84 + 0.16 * smoothstep(0.15, 0.55, amt) + 0.08 * open_blend * u;
        let rt60_mid = (rt60_base * regime_scale).clamp(0.20, 4.55);

        // Long-wavelength propagation (< 260 Hz) attenuates far less over distance outdoors & in halls
        let rt60_lo = (rt60_mid * (1.18 + 0.30 * open_blend)).clamp(rt60_mid, 5.6);

        // High-frequency air absorption (> fc_hf): faster decay as damping, size, and openness rise
        let hf_ratio = (0.64 - 0.34 * damp - 0.16 * open_blend - 0.08 * u).clamp(0.16, 0.74);
        let rt60_hf = (rt60_mid * hf_ratio).clamp(0.08, rt60_mid);

        // Coupled-volume 2-group decay law (DiffGFDN-16):
        // Group 1 (0..8, local booth/stage shell) decays faster in studio/booth regimes
        // to produce a genuine double-slope Energy Decay Curve, converging to 1.0 in open air.
        let g1_rt_ratio = 0.78 + 0.22 * smoothstep(0.35, 0.70, amt);
        for i in 0..N_FDN {
            let tau_s = FDN_BASE_MS[i] * 0.001 * size;
            let grp_scale = if i < N_GROUP { g1_rt_ratio } else { 1.0 };
            let rt_lo_i = (rt60_lo * grp_scale).max(0.12);
            let rt_mid_i = (rt60_mid * grp_scale).max(0.10);
            let rt_hf_i = (rt60_hf * grp_scale).max(0.06);
            let g_lo = 10.0_f64.powf(-3.0 * tau_s / rt_lo_i).clamp(0.0, 0.988);
            let g_mid = 10.0_f64.powf(-3.0 * tau_s / rt_mid_i).clamp(0.0, g_lo);
            let g_hf = 10.0_f64.powf(-3.0 * tau_s / rt_hf_i).clamp(0.0, g_mid);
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

        // 0. Near-Field Haas-zone precedence bounce (1.3..6.7 ms) + passive inter-harmonic
        //    diffuse cloud (4..18 ms, 180..2200 Hz): active smoothly even at low room (0.02..0.25),
        //    mono-coherent so it adds 3D body weight without degrading close-mic L/R correlation.
        let mut nf_l = 0.0;
        let mut nf_r = 0.0;
        for &(ms, g) in &NEAR_FIELD_TAPS {
            let d_l = ((ms - ang * 0.15) * 0.001 * self.fs).max(2.0);
            let d_r = ((ms + ang * 0.15) * 0.001 * self.fs).max(2.0);
            nf_l += self.er_l.read_linear(d_l) * g;
            nf_r += self.er_r.read_linear(d_r) * g;
        }
        let nf_env = smoothstep(0.0, 0.04, amt) * (1.0 - 0.45 * dist) * (1.0 - 0.55 * self.open_blend);
        let nf_wet = 0.11 * nf_env;
        let nf_out_l = self.nf_lp_l.process(nf_l) * nf_wet;
        let nf_out_r = self.nf_lp_r.process(nf_r) * nf_wet;

        let cloud_env = smoothstep(0.0, 0.06, amt) * (1.0 - 0.50 * self.open_blend);
        let cloud = self.nf_cloud.process(0.5 * (warm_l + warm_r)) * (0.070 * cloud_env);

        // Directional Room-Feed Tilt: gentle 1-pole HF air-absorption pre-filter + warm
        // 180-900 Hz omnidirectional body bloom feeding the 6-wall SDN and DiffGFDN-16
        // while keeping the direct on-axis microphone signal crisp and unmuddied.
        let (send_l, send_r) = self.room_tilt.process_stereo(warm_l, warm_r);

        // 1a. Hybrid 6-Wall Unitary SDN + wooden studio booth early-reflection core (3.1 .. 28.4 ms)
        //     with Givens-rotated orthogonal wall scattering and warm 4.5 kHz wood absorption.
        let booth_size = 0.80 + 0.25 * size;
        let (sdn_l, sdn_r) = self.sdn6.process_stereo(self.fs, send_l, send_r, booth_size, ang);
        let mut booth_l = 0.0;
        let mut booth_r = 0.0;
        for (idx, &(ms, gl, gr)) in BOOTH_ER_TAPS.iter().enumerate() {
            let wall_shift = if idx % 2 == 0 { -ang * 0.6 } else { ang * 0.6 };
            let d_l = ((ms * booth_size + wall_shift) * 0.001 * self.fs).max(2.0);
            let d_r = ((ms * booth_size - wall_shift) * 0.001 * self.fs).max(2.0);
            booth_l += self.er_l.read_cubic(d_l) * gl * g_ang_l;
            booth_r += self.er_r.read_cubic(d_r) * gr * g_ang_r;
        }
        // Energy-matched hybrid 6-wall wooden booth SDN + booth ER taps:
        // SDN enriches studio booth early density (amt <= 0.40) and fades cleanly to 0 in open air (amt >= 0.68).
        let sdn_w = 0.56 * (1.0 - smoothstep(0.40, 0.68, amt));
        booth_l = self.booth_lp_l.process(booth_l * 0.44 + sdn_l * sdn_w);
        booth_r = self.booth_lp_r.process(booth_r * 0.44 + sdn_r * sdn_w);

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
        let in_l_fdn = send_l + er_out_l * 0.22 + booth_l * 0.16;
        let in_r_fdn = send_r + er_out_r * 0.22 + booth_r * 0.16;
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
            x[i] = x_fb[i] + (0.50 * self.open_blend) * lo;
        }

        // 2-Group Coupled-Volume DiffGFDN-16 strictly orthogonal aperture matrix (~48 FLOPs, zero heap alloc)
        let mixed = coupled_gfdn16(x_fb, self.aperture_theta);
        let side_inj = 0.65 + 0.25 * self.open_blend;
        for i in 0..N_FDN {
            // Balanced even/odd L/R injection: alternating-sign tapout cancels coherent direct surge
            // while preserving rich, fully diffused 16-channel coupled-volume stereo reverb bloom.
            let ch_in = if (i & 1) == 0 {
                mono_hp + side_in * side_inj
            } else {
                -(mono_hp - side_in * side_inj)
            };
            self.fdn_delays[i].write(mixed[i] + ch_in * self.fdn_inj);
        }

        // Energy-matched 2-group stereo tapout with regime-aware Group 2 polarity control:
        // Group 1 (0..8, local booth/stage) stays naturally decorrelated; Group 2 (8..16, hall/monument)
        // smoothly shifts toward anti-correlated outdoor stereo readout as wide_outdoor -> 1.
        let g1_l = (x[0] - x[2] + x[4] - x[6]) * 0.2263;
        let g1_r = (x[1] - x[3] + x[5] - x[7]) * 0.2263;
        let g2_l = (x[8] - x[10] + x[12] - x[14]) * 0.2263;
        let g2_r_orth = (x[9] - x[11] + x[13] - x[15]) * 0.2263;
        let anti_w = 0.85 * self.wide_outdoor;
        let orth_w = (1.0 - anti_w * anti_w).max(0.0).sqrt();
        let g2_r = orth_w * g2_r_orth - anti_w * g2_l;
        let tail_l = g1_l + g2_l;
        let tail_r = g1_r + g2_r;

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

        let er_mix_l = nf_out_l + cloud + booth_l * booth_wet + er_out_l * 0.48 * wet;
        let er_mix_r = nf_out_r + cloud + booth_r * booth_wet + er_out_r * 0.48 * wet;
        self.last_room_pressure = 0.25 * (er_mix_l + er_mix_r + (tail_l + tail_r) * tail_wet);

        let raw_l = dry_l + er_mix_l + tail_l * tail_scale * tail_wet;
        let raw_r = dry_r + er_mix_r + tail_r * tail_scale * tail_wet;

        // Regime-aware stereo width & polarity control:
        // - Close-mic studio booth (amt <= 0.30): tighten side energy for honest near-mono spot-mic
        //   coherence (lr_corr >= 0.98) even when instruments pass default mic_spread ~ 1.0, while
        //   preserving stereo booth ER decorrelation when mic_spread >= 0.75.
        // - Medium hall (amt ~ 0.40..0.55): natural stereo field.
        // - Wide outdoor / monument field (amt >= 0.65): unit-magnitude spaced-mic allpass phase
        //   dispersion on R above ~760 Hz + anti-correlated DiffGFDN-16 Group 2 readout (keeps
        //   low fundamentals mono-compatible while decorrelating the outdoor harmonic field).
        let raw_spread = self.mic_spread.clamp(0.0, 1.25);
        let close_booth = 1.0 - smoothstep(0.28, 0.48, amt);
        let wide_booth_req = smoothstep(0.55, 0.72, raw_spread);
        // Close-mic studio booth (amt <= 0.28): narrow/default spread focuses tightly (0.24x),
        // while wide-spread instruments (e.g. reed.rs 1.02) softly converge near ~0.48 so close-mic
        // recordings stay mono-honest (lr_corr >= 0.98) while preserving ER stereo decorrelation.
        let booth_target = (0.24 * raw_spread) * (1.0 - wide_booth_req)
            + raw_spread.min(0.52) * wide_booth_req;
        let booth_spread = raw_spread + close_booth * (booth_target - raw_spread);
        let outdoor_spread = 1.0 + 0.22 * smoothstep(0.55, 0.85, amt);
        let spread = (booth_spread * outdoor_spread).clamp(0.0, 1.45);
        let mid = 0.5 * (raw_l + raw_r);
        let side = 0.5 * (raw_l - raw_r) * spread;
        let out_l = mid + side;
        let out_r = self.outdoor_ap_r.process(mid - side);

        // Optional wired AcousticSpaceFloor (exact 0.0 when disabled or amt <= 0.05)
        let (fl, fr) = self.space_floor.tick_stereo();
        (out_l + fl, out_r + fr)
    }
}

/// Fast 8-channel orthonormal cyclic Householder reflection matrix (`||v||_2 == ||x||_2`).
#[inline]
fn householder8(x: [f64; N_GROUP]) -> [f64; N_GROUP] {
    let sum = x[0] + x[1] + x[2] + x[3] + x[4] + x[5] + x[6] + x[7];
    let s = 0.25 * sum;
    let mut out = [0.0; N_GROUP];
    for i in 0..N_GROUP {
        out[(i + 1) & 7] = x[i] - s;
    }
    out
}

/// Strictly orthonormal 2-group coupled-volume `DiffGFDN-16` aperture mixing matrix
/// (Das et al. arXiv:2508.06686):
/// `A(theta) = [[cos(theta) * U1, -sin(theta) * U2], [sin(theta) * U1, cos(theta) * U2]]`,
/// satisfying `A^T * A = I_16` to machine precision for all `theta`.
#[inline]
fn coupled_gfdn16(x: [f64; N_FDN], theta: f64) -> [f64; N_FDN] {
    let mut g1 = [0.0; N_GROUP];
    let mut g2 = [0.0; N_GROUP];
    for i in 0..N_GROUP {
        g1[i] = x[i];
        g2[i] = x[i + N_GROUP];
    }
    let u1 = householder8(g1);
    let u2 = householder8(g2);
    let c = theta.cos();
    let s = theta.sin();
    let mut out = [0.0; N_FDN];
    for i in 0..N_GROUP {
        out[i] = c * u1[i] - s * u2[i];
        out[i + N_GROUP] = s * u1[i] + c * u2[i];
    }
    out
}

/// Fast 16-channel orthonormal cyclic Householder reflection matrix:
/// `v[(i + 1) & 15] = x[i] - (2 / 16) * sum(x)` — 33 FLOPs, zero heap allocs,
/// strictly lossless (`||v||_2 == ||x||_2`) with zero self-loop flutter echo.
#[inline]
#[allow(dead_code)]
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

    #[test]
    fn sdn6_scattering_is_strictly_unitary() {
        let x = [0.71, -0.43, 0.29, -0.88, 0.54];
        let norm_in: f64 = x.iter().map(|v| v * v).sum();
        for &ang in &SDN_WALL_ANGLES {
            let b = ang * 0.618_033_988_7;
            let y = sdn5_unitary_scatter(x, ang.cos(), ang.sin(), b.cos(), b.sin());
            let norm_out: f64 = y.iter().map(|v| v * v).sum();
            assert!(
                (norm_in - norm_out).abs() < 1e-12,
                "sdn5_unitary_scatter must preserve L2 norm at ang={ang}: in={norm_in}, out={norm_out}"
            );
        }
    }

    #[test]
    fn coupled_gfdn16_is_strictly_orthonormal() {
        let mut x = [0.0; N_FDN];
        for i in 0..N_FDN {
            x[i] = ((i as f64 + 1.0) * 0.91).sin();
        }
        let norm_in: f64 = x.iter().map(|v| v * v).sum();
        for &theta in &[0.0, 0.30, 0.55, 0.78, 1.25] {
            let y = coupled_gfdn16(x, theta);
            let norm_out: f64 = y.iter().map(|v| v * v).sum();
            assert!(
                (norm_in - norm_out).abs() < 1e-12,
                "coupled_gfdn16 must preserve L2 norm at theta={theta}: in={norm_in}, out={norm_out}"
            );
        }
    }

    #[test]
    fn stereo_polarity_tracks_room_regime_from_mono_booth_to_outdoor_monument() {
        let fs = 48_000.0;
        let measure_lr_corr = |amt: f64, spread: f64| -> f64 {
            let mut amb = StageAmbience::new(fs);
            amb.amount = amt;
            amb.room_size = 0.84;
            amb.mic_spread = spread;
            amb.source_distance = 0.25;
            amb.update();
            let n = (fs * 0.6) as usize;
            let settle = (fs * 0.1) as usize;
            let mut dot = 0.0;
            let mut el = 0.0;
            let mut er = 0.0;
            for i in 0..n {
                // Trumpet-like harmonic complex (440 + 880 + 1320 Hz)
                let t = i as f64 / fs;
                let s = 0.25 * (TWO_PI * 440.0 * t).sin()
                    + 0.35 * (TWO_PI * 880.0 * t).sin()
                    + 0.20 * (TWO_PI * 1320.0 * t).sin();
                let (l, r) = amb.process_stereo(s, s);
                if i >= settle {
                    dot += l * r;
                    el += l * l;
                    er += r * r;
                }
            }
            dot / (el * er).sqrt().max(1e-18)
        };

        // Close-mic studio booth (room=0.28, default narrow spread=0.51): near-mono >= 0.98
        let corr_booth = measure_lr_corr(0.28, 0.51);
        assert!(
            corr_booth >= 0.975,
            "expected near-mono close-mic studio booth lr_corr >= 0.975, got {corr_booth:+.4}"
        );

        // Wide outdoor monument field (room=0.78): anti-correlated negative lr_corr
        let corr_outdoor = measure_lr_corr(0.78, 0.50);
        assert!(
            corr_outdoor < -0.15,
            "expected anti-correlated outdoor monument lr_corr < -0.15, got {corr_outdoor:+.4}"
        );
    }

    #[test]
    fn acoustic_stage_presets_and_directional_room_feed_are_lush_decorrelated_and_mono_safe() {
        let fs = 48_000.0;
        let presets = [
            AcousticStagePreset::StudioBooth,
            AcousticStagePreset::RecitalWood,
            AcousticStagePreset::StoneChapel,
            AcousticStagePreset::ScoringStage,
        ];

        let mut tail_energies = [0.0; 4];
        for (p_idx, &preset) in presets.iter().enumerate() {
            let mut amb = StageAmbience::new(fs);
            amb.set_stage_preset(preset);

            // Strictly passive: silence in -> exact zero out
            for _ in 0..32 {
                assert_eq!(amb.process_stereo(0.0, 0.0), (0.0, 0.0));
            }

            // 1. Impulse response check: finite output, smooth decay, stereo decorrelation in wet tail
            let n_ir = (fs * 1.2) as usize;
            let mut ir_l = vec![0.0; n_ir];
            let mut ir_r = vec![0.0; n_ir];
            for i in 0..n_ir {
                let imp = if i == 0 { 1.0 } else { 0.0 };
                let (l, r) = amb.process_stereo(imp, imp);
                assert!(l.is_finite() && r.is_finite(), "non-finite IR for {preset:?} at i={i}");
                ir_l[i] = l;
                ir_r[i] = r;
            }

            let e_early: f64 = ir_l[(fs * 0.004) as usize..(fs * 0.12) as usize]
                .iter()
                .zip(&ir_r[(fs * 0.004) as usize..(fs * 0.12) as usize])
                .map(|(l, r)| 0.5 * (l * l + r * r))
                .sum();
            let e_late: f64 = ir_l[(fs * 0.45) as usize..(fs * 1.15) as usize]
                .iter()
                .zip(&ir_r[(fs * 0.45) as usize..(fs * 1.15) as usize])
                .map(|(l, r)| 0.5 * (l * l + r * r))
                .sum();
            assert!(
                e_early > 1e-4 && e_early > e_late,
                "expected smooth decay for {preset:?}: early={e_early:.5}, late={e_late:.5}"
            );
            tail_energies[p_idx] = e_late;

            // Stereo decorrelation in the wet reflection/tail window (8..220 ms)
            let w0 = (fs * 0.008) as usize;
            let w1 = (fs * 0.220) as usize;
            let mut dot = 0.0;
            let mut el = 0.0;
            let mut er = 0.0;
            for i in w0..w1 {
                dot += ir_l[i] * ir_r[i];
                el += ir_l[i] * ir_l[i];
                er += ir_r[i] * ir_r[i];
            }
            let wet_corr = (dot / (el * er).sqrt().max(1e-18)).abs();
            assert!(
                wet_corr < 0.72,
                "expected stereo decorrelation in wet window for {preset:?}, got |corr|={wet_corr:.3}"
            );

            // 2. Sustained harmonic tone: zero mono-downmix cancellation
            let mut amb_s = StageAmbience::new(fs);
            amb_s.set_stage_preset(preset);
            let n_tone = (fs * 0.5) as usize;
            let settle = (fs * 0.12) as usize;
            let mut stereo_e = 0.0;
            let mut mono_e = 0.0;
            for i in 0..n_tone {
                let t = i as f64 / fs;
                let s = 0.35 * (TWO_PI * 330.0 * t).sin()
                    + 0.25 * (TWO_PI * 660.0 * t).sin()
                    + 0.15 * (TWO_PI * 1320.0 * t).sin();
                let (l, r) = amb_s.process_stereo(s, s);
                assert!(l.is_finite() && r.is_finite());
                if i >= settle {
                    stereo_e += 0.5 * (l * l + r * r);
                    let m = 0.5 * (l + r);
                    mono_e += m * m;
                }
            }
            let mono_ratio = mono_e / stereo_e.max(1e-18);
            assert!(
                mono_ratio >= 0.72,
                "mono-downmix cancellation detected for {preset:?}: mono/stereo energy ratio={mono_ratio:.3}"
            );
        }

        // StoneChapel must have longer/richer late tail energy than StudioBooth
        assert!(
            tail_energies[2] > tail_energies[0] * 3.0,
            "expected StoneChapel late tail ({:.5}) >> StudioBooth ({:.5})",
            tail_energies[2],
            tail_energies[0]
        );

        // 3. Verify directional RoomFeedTilt warms 180-900 Hz body while rolling off > 4 kHz fizz
        let mut tilt = RoomFeedTilt::new(fs);
        tilt.update(fs, 0.65, 0.50, 0.50);
        let probe_gain = |freq_hz: f64| -> f64 {
            let mut t = RoomFeedTilt::new(fs);
            t.update(fs, 0.65, 0.50, 0.50);
            let mut in_e = 0.0;
            let mut out_e = 0.0;
            for i in 0..4096 {
                let s = (TWO_PI * freq_hz * i as f64 / fs).sin();
                let (l, r) = t.process_stereo(s, s);
                if i >= 1024 {
                    in_e += s * s;
                    out_e += 0.5 * (l * l + r * r);
                }
            }
            10.0 * (out_e / in_e.max(1e-18)).log10()
        };
        let g_400 = probe_gain(400.0);
        let g_6000 = probe_gain(6000.0);
        assert!(
            g_400 > g_6000 + 3.5,
            "expected directional RoomFeedTilt to favor 400 Hz body ({g_400:+.2} dB) over 6 kHz fizz ({g_6000:+.2} dB)"
        );
    }
}
