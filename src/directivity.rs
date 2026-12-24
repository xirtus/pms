//! Pure-Rust 3D multipole acoustic radiation directivity and virtual microphone stage.
//!
//! Zero external dependencies, zero heap allocations in the audio hot path, and zero
//! `unwrap()` calls. Analytical coefficients combine low/mid/high multipole weights
//! (monopole, dipole, quadrupole Legendre `P2`) with a circular-piston `ka = 2πfa/c`
//! beaming term inspired by TU Berlin / BYU spherical anechoic directivity measurements.

use std::f64::consts::TAU;

/// Speed of sound in dry air at 20°C (m/s).
pub const SPEED_OF_SOUND_MPS: f64 = 343.2;

/// Minimum safe microphone distance (m) to prevent inverse-square blowup.
pub const MIN_DISTANCE_M: f64 = 0.05;

/// Reference distance (m) where inverse-square distance attenuation equals 0 dB.
pub const REF_DISTANCE_M: f64 = 1.0;

/// Linear gain floor (-120 dB) for safe dB conversions and diffraction tails.
const FLOOR_GAIN: f64 = 1e-6;

/// Acoustic multipole weighting for a single frequency band.
///
/// The angular radiation magnitude along angle `theta` from the instrument's forward
/// axis (`+z`, azimuth = 0, elevation = 0) combines:
/// - `monopole`: `1`
/// - `dipole`: `cos(theta)`
/// - `quadrupole`: `0.5 * (3 * cos²(theta) - 1)`
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MultipoleWeights {
    pub monopole: f64,
    pub dipole: f64,
    pub quadrupole: f64,
}

impl MultipoleWeights {
    pub const fn new(monopole: f64, dipole: f64, quadrupole: f64) -> Self {
        Self {
            monopole,
            dipole,
            quadrupole,
        }
    }

    #[inline]
    fn lerp(self, other: Self, t: f64) -> Self {
        let k = t.clamp(0.0, 1.0);
        Self {
            monopole: self.monopole + (other.monopole - self.monopole) * k,
            dipole: self.dipole + (other.dipole - self.dipole) * k,
            quadrupole: self.quadrupole + (other.quadrupole - self.quadrupole) * k,
        }
    }

    #[inline]
    fn eval_normalized(self, cos_theta: f64) -> f64 {
        let c = cos_theta.clamp(-1.0, 1.0);
        let p2 = 0.5 * (3.0 * c * c - 1.0);
        let on_axis = self.monopole + self.dipole + self.quadrupole;
        let denom = if on_axis.abs() > FLOOR_GAIN {
            on_axis
        } else {
            1.0
        };
        let raw = self.monopole + self.dipole * c + self.quadrupole * p2;
        (raw / denom).abs().max(FLOOR_GAIN)
    }
}

/// Analytical 3D acoustic radiation profile for an instrument or voice.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct DirectivityProfile {
    pub name: &'static str,
    /// Characteristic radiating aperture radius `a` in meters (drives `ka = 2πfa/c`).
    pub radius_m: f64,
    /// Blend `[0, 1]` of circular-piston / horn `ka` beaming vs pure multipole pattern.
    pub horn_beaming: f64,
    /// Low-frequency multipole weights (around `low_hz` and below).
    pub low: MultipoleWeights,
    /// Mid-frequency multipole weights (between `low_hz` and `high_hz`).
    pub mid: MultipoleWeights,
    /// High-frequency multipole weights (around `high_hz` and above).
    pub high: MultipoleWeights,
    /// Low-to-mid crossover frequency (Hz).
    pub low_hz: f64,
    /// Mid-to-high crossover frequency (Hz).
    pub high_hz: f64,
    /// Minimum diffraction tail floor (linear gain) preventing pathological hard nulls.
    pub diffraction_floor: f64,
}

impl DirectivityProfile {
    /// Flared brass bell (trumpet / trombone / horn-like forward beaming at high `ka`).
    pub const fn brass_bell() -> Self {
        Self {
            name: "brass_bell",
            radius_m: 0.064,
            horn_beaming: 0.92,
            low: MultipoleWeights::new(0.88, 0.12, 0.00),
            mid: MultipoleWeights::new(0.44, 0.42, 0.14),
            high: MultipoleWeights::new(0.18, 0.46, 0.36),
            low_hz: 260.0,
            high_hz: 3200.0,
            diffraction_floor: 0.06,
        }
    }

    /// Conical flugelhorn bell: wider mouth with slightly softer upper-mid projection.
    pub const fn flugelhorn_bell() -> Self {
        Self {
            name: "flugelhorn_bell",
            radius_m: 0.082,
            horn_beaming: 0.78,
            low: MultipoleWeights::new(0.90, 0.10, 0.00),
            mid: MultipoleWeights::new(0.50, 0.38, 0.12),
            high: MultipoleWeights::new(0.24, 0.44, 0.32),
            low_hz: 240.0,
            high_hz: 2900.0,
            diffraction_floor: 0.08,
        }
    }

    /// Saxophone hybrid radiator (open tone holes + upturned bell).
    pub const fn sax_hybrid() -> Self {
        Self {
            name: "sax_hybrid",
            radius_m: 0.052,
            horn_beaming: 0.48,
            low: MultipoleWeights::new(0.86, 0.10, 0.04),
            mid: MultipoleWeights::new(0.52, 0.28, 0.20),
            high: MultipoleWeights::new(0.32, 0.38, 0.30),
            low_hz: 280.0,
            high_hz: 3400.0,
            diffraction_floor: 0.12,
        }
    }

    /// Clarinet cylindrical bore with tone-hole array.
    pub const fn clarinet_bore() -> Self {
        Self {
            name: "clarinet_bore",
            radius_m: 0.032,
            horn_beaming: 0.32,
            low: MultipoleWeights::new(0.92, 0.06, 0.02),
            mid: MultipoleWeights::new(0.60, 0.22, 0.18),
            high: MultipoleWeights::new(0.38, 0.34, 0.28),
            low_hz: 320.0,
            high_hz: 3800.0,
            diffraction_floor: 0.16,
        }
    }

    /// Violin spruce top plate / f-hole dipole-quadrupole radiator.
    pub const fn violin_plate() -> Self {
        Self {
            name: "violin_plate",
            radius_m: 0.095,
            horn_beaming: 0.26,
            low: MultipoleWeights::new(0.84, 0.14, 0.02),
            mid: MultipoleWeights::new(0.42, 0.38, 0.20),
            high: MultipoleWeights::new(0.28, 0.36, 0.36),
            low_hz: 300.0,
            high_hz: 2800.0,
            diffraction_floor: 0.14,
        }
    }

    /// Cello bowed plate radiator with broader low-mid aperture.
    pub const fn cello_plate() -> Self {
        Self {
            name: "cello_plate",
            radius_m: 0.165,
            horn_beaming: 0.30,
            low: MultipoleWeights::new(0.80, 0.18, 0.02),
            mid: MultipoleWeights::new(0.40, 0.40, 0.20),
            high: MultipoleWeights::new(0.26, 0.38, 0.36),
            low_hz: 210.0,
            high_hz: 2400.0,
            diffraction_floor: 0.13,
        }
    }

    /// Acoustic guitar soundboard and soundhole radiator.
    pub const fn guitar_soundboard() -> Self {
        Self {
            name: "guitar_soundboard",
            radius_m: 0.140,
            horn_beaming: 0.34,
            low: MultipoleWeights::new(0.82, 0.16, 0.02),
            mid: MultipoleWeights::new(0.46, 0.36, 0.18),
            high: MultipoleWeights::new(0.28, 0.40, 0.32),
            low_hz: 220.0,
            high_hz: 2600.0,
            diffraction_floor: 0.12,
        }
    }

    /// Human vocal mouth aperture with gentle head-baffle diffraction.
    pub const fn vocal_mouth() -> Self {
        Self {
            name: "vocal_mouth",
            radius_m: 0.028,
            horn_beaming: 0.52,
            low: MultipoleWeights::new(0.90, 0.10, 0.00),
            mid: MultipoleWeights::new(0.56, 0.36, 0.08),
            high: MultipoleWeights::new(0.30, 0.46, 0.24),
            low_hz: 320.0,
            high_hz: 3600.0,
            diffraction_floor: 0.11,
        }
    }

    /// Returns all 8 built-in radiation presets.
    pub const fn all_presets() -> [Self; 8] {
        [
            Self::brass_bell(),
            Self::flugelhorn_bell(),
            Self::sax_hybrid(),
            Self::clarinet_bore(),
            Self::violin_plate(),
            Self::cello_plate(),
            Self::guitar_soundboard(),
            Self::vocal_mouth(),
        ]
    }

    /// Dimensionless Helmholtz number `ka = 2π * f * a / c`.
    #[inline]
    pub fn helmholtz_ka(&self, freq_hz: f64) -> f64 {
        let f = freq_hz.max(0.0);
        TAU * f * self.radius_m.max(0.0) / SPEED_OF_SOUND_MPS
    }

    /// Smoothly interpolated multipole weights at `freq_hz`.
    #[inline]
    pub fn weights_at(&self, freq_hz: f64) -> MultipoleWeights {
        let f = freq_hz.max(1.0);
        let lo = self.low_hz.max(20.0);
        let hi = self.high_hz.max(lo + 10.0);
        let log_f = f.ln();
        let log_lo = lo.ln();
        let log_hi = hi.ln();
        let log_mid = 0.5 * (log_lo + log_hi);

        if log_f <= log_mid {
            let t = (log_f - log_lo) / (log_mid - log_lo).max(1e-6);
            self.low.lerp(self.mid, smoothstep(t))
        } else {
            let t = (log_f - log_mid) / (log_hi - log_mid).max(1e-6);
            self.mid.lerp(self.high, smoothstep(t))
        }
    }

    /// Exact analytical linear radiation gain at `(freq_hz, azimuth_rad, elevation_rad)`
    /// normalized to `1.0` (0 dB) on-axis (`azimuth = 0, elevation = 0`).
    pub fn gain_linear(&self, freq_hz: f64, azimuth_rad: f64, elevation_rad: f64) -> f64 {
        if !freq_hz.is_finite() || !azimuth_rad.is_finite() || !elevation_rad.is_finite() {
            return 1.0;
        }
        let cos_theta = (elevation_rad.cos() * azimuth_rad.cos()).clamp(-1.0, 1.0);
        let sin_theta = (1.0 - cos_theta * cos_theta).max(0.0).sqrt();

        let multipole = self.weights_at(freq_hz).eval_normalized(cos_theta);

        let ka = self.helmholtz_ka(freq_hz);
        let x = ka * sin_theta;
        let piston_raw = circular_piston_directivity(x);
        // Smooth rear-hemisphere shadow for flared apertures at high ka.
        let rear_factor = if cos_theta >= 0.0 {
            1.0
        } else {
            let ka_shadow = (ka / (ka + 1.5)).clamp(0.0, 1.0);
            1.0 - 0.55 * ka_shadow * (-cos_theta)
        };
        let piston = (piston_raw.abs() * rear_factor).clamp(self.diffraction_floor, 1.0);

        let hb = self.horn_beaming.clamp(0.0, 1.0);
        let blended = multipole * (1.0 - hb) + (multipole * piston) * hb;
        blended.clamp(self.diffraction_floor.min(1.0).max(FLOOR_GAIN), 1.0)
    }

    /// Exact analytical radiation gain in dB relative to on-axis (`0 dB`).
    #[inline]
    pub fn band_gain_db(&self, freq_hz: f64, azimuth_rad: f64, elevation_rad: f64) -> f64 {
        linear_to_db(self.gain_linear(freq_hz, azimuth_rad, elevation_rad))
    }
}

/// Virtual microphone polar pattern presets.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MicPattern {
    Omni,
    Cardioid,
    Supercardioid,
    Figure8,
    Ribbon,
    LargeCondenserU87,
}

impl MicPattern {
    /// Polar sensitivity magnitude for sound arriving at `incidence_angle_rad` off-axis.
    ///
    /// `0.0` is directly on-axis; `PI / 2` is 90° off-axis.
    #[inline]
    pub fn gain(self, incidence_angle_rad: f64) -> f64 {
        if !incidence_angle_rad.is_finite() {
            return 1.0;
        }
        let c = incidence_angle_rad.cos();
        match self {
            Self::Omni => 1.0,
            Self::Cardioid => (0.5 + 0.5 * c).abs(),
            Self::Supercardioid => (0.37 + 0.63 * c).abs(),
            Self::Figure8 | Self::Ribbon => c.abs(),
            Self::LargeCondenserU87 => (0.46 + 0.54 * c).abs(),
        }
    }

    /// Intrinsic HF voicing ceiling (Hz) capturing capsule/ribbon character.
    #[inline]
    pub const fn hf_ceiling_hz(self) -> f64 {
        match self {
            Self::Omni => 20_000.0,
            Self::Cardioid => 17_500.0,
            Self::Supercardioid => 18_000.0,
            Self::Figure8 => 16_000.0,
            Self::Ribbon => 11_500.0,
            Self::LargeCondenserU87 => 16_500.0,
        }
    }
}

/// 3D placement and aiming pose of a virtual microphone relative to the source.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MicPose {
    /// Horizontal angle around the source (radians; `0` = directly in front).
    pub azimuth_rad: f64,
    /// Vertical angle relative to the horizontal plane (radians; `0` = level).
    pub elevation_rad: f64,
    /// Distance from the acoustic center in meters (clamped to `>= MIN_DISTANCE_M`).
    pub distance_m: f64,
    /// Capsule aiming yaw offset relative to pointing straight at the source (radians).
    pub yaw_rad: f64,
}

impl MicPose {
    pub const fn new(azimuth_rad: f64, elevation_rad: f64, distance_m: f64, yaw_rad: f64) -> Self {
        Self {
            azimuth_rad,
            elevation_rad,
            distance_m,
            yaw_rad,
        }
    }

    /// On-axis microphone at `distance_m` facing straight at the source.
    pub const fn front(distance_m: f64) -> Self {
        Self::new(0.0, 0.0, distance_m, 0.0)
    }

    #[inline]
    pub fn safe_distance_m(self) -> f64 {
        if self.distance_m.is_finite() {
            self.distance_m.max(MIN_DISTANCE_M)
        } else {
            REF_DISTANCE_M
        }
    }
}

/// Virtual microphone combining polar pattern and 3D pose.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct VirtualMic {
    pub pattern: MicPattern,
    pub pose: MicPose,
}

impl VirtualMic {
    pub const fn new(pattern: MicPattern, pose: MicPose) -> Self {
        Self { pattern, pose }
    }

    /// Polar gain at the microphone's current capsule aiming angle (`pose.yaw_rad`).
    #[inline]
    pub fn pattern_gain(&self) -> f64 {
        self.pattern.gain(self.pose.yaw_rad)
    }

    /// Inverse-square pressure attenuation `REF_DISTANCE_M / d` (clamped at `MIN_DISTANCE_M`).
    #[inline]
    pub fn distance_gain(distance_m: f64) -> f64 {
        let d = if distance_m.is_finite() {
            distance_m.max(MIN_DISTANCE_M)
        } else {
            REF_DISTANCE_M
        };
        REF_DISTANCE_M / d
    }

    /// ISO 9613-1 inspired atmospheric absorption coefficient in dB/m (20°C, 50% RH).
    #[inline]
    pub fn air_absorption_alpha_db_per_m(freq_hz: f64) -> f64 {
        if !freq_hz.is_finite() || freq_hz <= 0.0 {
            return 0.0;
        }
        let f_khz = freq_hz * 0.001;
        0.0013 * f_khz * f_khz + 0.0034 * f_khz.powf(1.25)
    }

    /// Linear air-absorption attenuation at `freq_hz` over `distance_m`.
    #[inline]
    pub fn air_absorption_gain(freq_hz: f64, distance_m: f64) -> f64 {
        let d = if distance_m.is_finite() {
            distance_m.max(0.0)
        } else {
            0.0
        };
        let atten_db = Self::air_absorption_alpha_db_per_m(freq_hz) * d;
        10.0_f64.powf(-atten_db / 20.0).clamp(FLOOR_GAIN, 1.0)
    }

    /// Effective 1-pole air-absorption lowpass cutoff (Hz) for real-time processing.
    #[inline]
    pub fn effective_air_lpf_hz(&self) -> f64 {
        let d = self.pose.safe_distance_m();
        // Smooth distance-driven HF darkening anchored below the capsule ceiling.
        let air_hz = 19_500.0 / (1.0 + 0.14 * (d - REF_DISTANCE_M).max(0.0));
        air_hz.min(self.pattern.hf_ceiling_hz()).clamp(1200.0, 20_000.0)
    }

    /// Combined analytical gain (linear) for a source with `profile` at `freq_hz`.
    pub fn total_gain_linear(&self, profile: &DirectivityProfile, freq_hz: f64) -> f64 {
        let d = self.pose.safe_distance_m();
        let src = profile.gain_linear(freq_hz, self.pose.azimuth_rad, self.pose.elevation_rad);
        let mic = self.pattern_gain();
        let dist = Self::distance_gain(d);
        let air = Self::air_absorption_gain(freq_hz, d);
        (src * mic * dist * air).max(0.0)
    }
}

#[derive(Clone, Copy, Debug)]
struct ChannelParams {
    gain_low: f64,
    gain_mid: f64,
    gain_high: f64,
    air_alpha: f64,
}

impl ChannelParams {
    #[inline]
    fn from_mic(fs: f64, profile: &DirectivityProfile, mic: &VirtualMic) -> Self {
        let d = mic.pose.safe_distance_m();
        let base = mic.pattern_gain() * VirtualMic::distance_gain(d);

        let g_lo = profile.gain_linear(220.0, mic.pose.azimuth_rad, mic.pose.elevation_rad)
            * VirtualMic::air_absorption_gain(220.0, d);
        let g_md = profile.gain_linear(1200.0, mic.pose.azimuth_rad, mic.pose.elevation_rad)
            * VirtualMic::air_absorption_gain(1200.0, d);
        let g_hi = profile.gain_linear(4800.0, mic.pose.azimuth_rad, mic.pose.elevation_rad)
            * VirtualMic::air_absorption_gain(4800.0, d);

        let air_hz = mic.effective_air_lpf_hz();
        Self {
            gain_low: (base * g_lo).clamp(0.0, 24.0),
            gain_mid: (base * g_md).clamp(0.0, 24.0),
            gain_high: (base * g_hi).clamp(0.0, 24.0),
            air_alpha: one_pole_alpha(air_hz, fs),
        }
    }

    #[inline]
    fn slew_toward(&mut self, target: Self, coeff: f64) {
        self.gain_low += (target.gain_low - self.gain_low) * coeff;
        self.gain_mid += (target.gain_mid - self.gain_mid) * coeff;
        self.gain_high += (target.gain_high - self.gain_high) * coeff;
        self.air_alpha += (target.air_alpha - self.air_alpha) * coeff;
    }
}

#[derive(Clone, Copy, Debug)]
struct MicChannelState {
    curr: ChannelParams,
    target: ChannelParams,
    lp_low: f64,
    lp_mid: f64,
    lp_air: f64,
}

impl MicChannelState {
    fn new(params: ChannelParams) -> Self {
        Self {
            curr: params,
            target: params,
            lp_low: 0.0,
            lp_mid: 0.0,
            lp_air: 0.0,
        }
    }

    #[inline]
    fn reset(&mut self) {
        self.curr = self.target;
        self.lp_low = 0.0;
        self.lp_mid = 0.0;
        self.lp_air = 0.0;
    }

    #[inline]
    fn process(&mut self, x: f64, alpha_low: f64, alpha_mid: f64, slew: f64) -> f64 {
        self.curr.slew_toward(self.target, slew);

        // Complementary 3-band split: low + mid + high = x (exact unity sum).
        self.lp_low += alpha_low * (x - self.lp_low);
        self.lp_mid += alpha_mid * (x - self.lp_mid);

        let low = self.lp_low;
        let mid = self.lp_mid - self.lp_low;
        let high = x - self.lp_mid;

        let shaped = low * self.curr.gain_low + mid * self.curr.gain_mid + high * self.curr.gain_high;

        // 1-pole air-absorption & mic HF damping filter.
        self.lp_air += self.curr.air_alpha * (shaped - self.lp_air);
        if self.lp_air.is_finite() {
            self.lp_air
        } else {
            self.lp_air = 0.0;
            0.0
        }
    }
}

/// Real-time zero-allocation stereo acoustic directivity and virtual microphone stage.
///
/// Uses a 3-band complementary beaming split, a 1-pole ISO 9613-1 inspired HF air
/// filter, and per-sample exponential parameter slewing so moving a virtual mic live
/// produces zero zipper noise.
#[derive(Clone, Debug)]
pub struct DirectivityStage {
    fs: f64,
    profile: DirectivityProfile,
    mics: [VirtualMic; 2],
    channels: [MicChannelState; 2],
    alpha_low: f64,
    alpha_mid: f64,
    slew_coeff: f64,
}

impl DirectivityStage {
    /// Create a new stereo directivity stage at sample rate `fs` (Hz).
    pub fn new(
        fs: f64,
        profile: DirectivityProfile,
        mic_l: VirtualMic,
        mic_r: VirtualMic,
    ) -> Self {
        let safe_fs = if fs.is_finite() && fs > 1000.0 {
            fs
        } else {
            48_000.0
        };
        let p_l = ChannelParams::from_mic(safe_fs, &profile, &mic_l);
        let p_r = ChannelParams::from_mic(safe_fs, &profile, &mic_r);

        // ~12 ms exponential smoothing time constant eliminates zipper noise on live moves.
        let tau_s = 0.012;
        let slew_coeff = (1.0 - (-1.0 / (safe_fs * tau_s)).exp()).clamp(1e-5, 0.25);

        Self {
            fs: safe_fs,
            profile,
            mics: [mic_l, mic_r],
            channels: [MicChannelState::new(p_l), MicChannelState::new(p_r)],
            alpha_low: one_pole_alpha(380.0, safe_fs),
            alpha_mid: one_pole_alpha(2400.0, safe_fs),
            slew_coeff,
        }
    }

    /// Update the 3D pose of virtual microphone `mic_idx` (`0` = left, `1` = right).
    ///
    /// Changes slew smoothly inside `process_sample` with zero zipper artifacts.
    #[inline]
    pub fn set_mic_pose(&mut self, mic_idx: usize, pose: MicPose) {
        if mic_idx >= 2 {
            return;
        }
        self.mics[mic_idx].pose = pose;
        self.channels[mic_idx].target =
            ChannelParams::from_mic(self.fs, &self.profile, &self.mics[mic_idx]);
    }

    /// Exact analytical source radiation gain in dB for UI/visualizers.
    #[inline]
    pub fn band_gain_db(&self, freq_hz: f64, azimuth_rad: f64, elevation_rad: f64) -> f64 {
        self.profile.band_gain_db(freq_hz, azimuth_rad, elevation_rad)
    }

    /// Active radiation profile.
    #[inline]
    pub fn profile(&self) -> &DirectivityProfile {
        &self.profile
    }

    /// Current virtual microphone pair `[left, right]`.
    #[inline]
    pub fn mics(&self) -> &[VirtualMic; 2] {
        &self.mics
    }

    /// Process a single mono acoustic source sample into stereo `(left, right)`.
    #[inline]
    pub fn process_sample(&mut self, mono_in: f64) -> (f64, f64) {
        let x = if mono_in.is_finite() { mono_in } else { 0.0 };
        let l = self.channels[0].process(x, self.alpha_low, self.alpha_mid, self.slew_coeff);
        let r = self.channels[1].process(x, self.alpha_low, self.alpha_mid, self.slew_coeff);
        (l, r)
    }

    /// Clear filter states and snap smoothed coefficients directly to their targets.
    pub fn reset(&mut self) {
        self.channels[0].reset();
        self.channels[1].reset();
    }
}

#[inline]
fn linear_to_db(gain: f64) -> f64 {
    20.0 * gain.max(FLOOR_GAIN).log10()
}

#[inline]
fn smoothstep(t: f64) -> f64 {
    let x = t.clamp(0.0, 1.0);
    x * x * (3.0 - 2.0 * x)
}

#[inline]
fn one_pole_alpha(cutoff_hz: f64, fs: f64) -> f64 {
    let fc = cutoff_hz.clamp(20.0, 0.45 * fs);
    (1.0 - (-TAU * fc / fs).exp()).clamp(1e-5, 0.999)
}

/// Far-field circular baffled piston directivity `2 * J1(x) / x`.
#[inline]
fn circular_piston_directivity(x: f64) -> f64 {
    let ax = x.abs();
    if ax < 1e-4 {
        return 1.0 - 0.125 * ax * ax;
    }
    2.0 * bessel_j1(ax) / ax
}

/// Accurate polynomial / asymptotic approximation of Bessel `J1(x)` for `x >= 0`.
///
/// Uses the classic Abramowitz & Stegun (9.4.4 / 9.4.6) rational forms with zero
/// external dependencies.
#[inline]
fn bessel_j1(x: f64) -> f64 {
    let ax = x.abs();
    let res = if ax < 8.0 {
        let y = ax * ax;
        let num = ax
            * (72362614232.0
                + y * (-7895059235.0
                    + y * (242396853.1
                        + y * (-2972611.439
                            + y * (15704.48260 + y * (-30.16036606))))));
        let den = 144725228442.0
            + y * (2300535178.0
                + y * (18583304.74
                    + y * (99447.43394 + y * (376.9991397 + y))));
        num / den
    } else {
        let z = 8.0 / ax;
        let y = z * z;
        let xx = ax - 2.356194491;
        let p = 1.0
            + y * (0.183105e-2
                + y * (-0.3516396496e-4
                    + y * (0.2457520174e-5 + y * (-0.240337019e-6))));
        let q = 0.04687499995
            + y * (-0.2002690873e-3
                + y * (0.8449199096e-5
                    + y * (-0.88228987e-6 + y * 0.105787412e-6)));
        (0.636619772 / ax).sqrt() * (xx.cos() * p - z * xx.sin() * q)
    };
    if x < 0.0 {
        -res
    } else {
        res
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f64::consts::PI;

    #[test]
    fn brass_bell_beams_at_4khz_and_is_nearly_omni_at_200hz() {
        let bell = DirectivityProfile::brass_bell();

        let on_200 = bell.band_gain_db(200.0, 0.0, 0.0);
        let side_200 = bell.band_gain_db(200.0, PI / 2.0, 0.0);
        let diff_200 = on_200 - side_200;

        let on_4k = bell.band_gain_db(4000.0, 0.0, 0.0);
        let side_4k = bell.band_gain_db(4000.0, PI / 2.0, 0.0);
        let diff_4k = on_4k - side_4k;

        assert!(on_200.abs() < 1e-9, "on-axis must be 0 dB, got {on_200}");
        assert!(on_4k.abs() < 1e-9, "on-axis must be 0 dB, got {on_4k}");
        assert!(
            diff_200 < 2.0,
            "brass bell at 200 Hz should be nearly omni, got diff = {diff_200:.2} dB"
        );
        assert!(
            diff_4k > 6.0,
            "brass bell at 4 kHz should beam > 6 dB on-axis vs 90°, got diff = {diff_4k:.2} dB"
        );
    }

    #[test]
    fn all_eight_presets_are_finite_and_normalized_on_axis() {
        for profile in DirectivityProfile::all_presets() {
            assert!(profile.radius_m > 0.0);
            for &freq in &[80.0, 250.0, 1000.0, 4000.0, 12000.0] {
                let on = profile.band_gain_db(freq, 0.0, 0.0);
                assert!(on.is_finite() && on.abs() < 1e-9, "{} @ {freq}: {on}", profile.name);
                for &az in &[PI / 4.0, PI / 2.0, PI] {
                    let g = profile.band_gain_db(freq, az, 0.0);
                    assert!(g.is_finite() && g <= 1e-9, "{} @ {freq}, az={az}: {g}", profile.name);
                }
            }
        }
    }

    #[test]
    fn omni_equal_all_angles_and_figure8_nulls_at_90_deg() {
        for &ang in &[0.0, PI / 6.0, PI / 3.0, PI / 2.0, 2.0 * PI / 3.0, PI] {
            let g = MicPattern::Omni.gain(ang);
            assert!((g - 1.0).abs() < 1e-12, "Omni gain at {ang} was {g}");
        }

        let fig8_front = MicPattern::Figure8.gain(0.0);
        let fig8_back = MicPattern::Figure8.gain(PI);
        let fig8_null = MicPattern::Figure8.gain(PI / 2.0);
        let ribbon_null = MicPattern::Ribbon.gain(-PI / 2.0);
        assert!((fig8_front - 1.0).abs() < 1e-12);
        assert!((fig8_back - 1.0).abs() < 1e-12);
        assert!(fig8_null < 1e-12, "Figure8 should null at 90°, got {fig8_null}");
        assert!(ribbon_null < 1e-12, "Ribbon should null at -90°, got {ribbon_null}");

        assert!((MicPattern::Cardioid.gain(0.0) - 1.0).abs() < 1e-12);
        assert!(MicPattern::Cardioid.gain(PI) < 1e-12);
    }

    #[test]
    fn distance_attenuates_energy_and_darkens_air_absorption() {
        let g_1m = VirtualMic::distance_gain(1.0);
        let g_2m = VirtualMic::distance_gain(2.0);
        let g_4m = VirtualMic::distance_gain(4.0);
        let g_zero = VirtualMic::distance_gain(0.0);

        assert!((g_1m / g_2m - 2.0).abs() < 1e-12);
        assert!((g_2m / g_4m - 2.0).abs() < 1e-12);
        assert!(g_zero.is_finite() && g_zero == VirtualMic::distance_gain(MIN_DISTANCE_M));

        let air_1k_1m = VirtualMic::air_absorption_gain(1000.0, 1.0);
        let air_8k_1m = VirtualMic::air_absorption_gain(8000.0, 1.0);
        let air_8k_10m = VirtualMic::air_absorption_gain(8000.0, 10.0);

        assert!(air_8k_1m < air_1k_1m, "air must absorb 8 kHz more than 1 kHz");
        assert!(air_8k_10m < air_8k_1m, "air must absorb more at 10 m than 1 m");

        let near = VirtualMic::new(MicPattern::Cardioid, MicPose::front(1.0));
        let far = VirtualMic::new(MicPattern::Cardioid, MicPose::front(12.0));
        assert!(far.effective_air_lpf_hz() < near.effective_air_lpf_hz());
    }

    #[test]
    fn stage_abrupt_pose_sweep_has_zero_zipper_spikes_and_stays_finite() {
        let fs = 48_000.0;
        let mic_l = VirtualMic::new(MicPattern::Cardioid, MicPose::front(1.0));
        let mic_r = VirtualMic::new(MicPattern::LargeCondenserU87, MicPose::new(0.4, 0.0, 1.2, 0.0));
        let mut stage = DirectivityStage::new(fs, DirectivityProfile::brass_bell(), mic_l, mic_r);

        // Warm up on a steady 1 kHz sine wave.
        let omega = TAU * 1000.0 / fs;
        let mut prev_l = 0.0;
        for i in 0..4800 {
            let x = (omega * i as f64).sin();
            let (l, r) = stage.process_sample(x);
            assert!(l.is_finite() && r.is_finite());
            prev_l = l;
        }

        // Trigger an abrupt 90° azimuth + distance jump on mic L.
        stage.set_mic_pose(0, MicPose::new(PI / 2.0, 0.25, 3.5, 0.35));

        let mut max_step_delta = 0.0_f64;
        for i in 4800..9600 {
            let x = (omega * i as f64).sin();
            let (l, r) = stage.process_sample(x);
            assert!(l.is_finite() && r.is_finite());
            assert!(l.abs() < 2.5 && r.abs() < 2.5, "output exceeded safe bounds: {l}, {r}");
            let delta = (l - prev_l).abs();
            if delta > max_step_delta {
                max_step_delta = delta;
            }
            prev_l = l;
        }

        // Max natural per-sample delta of a unit 1 kHz sine at 48 kHz is ~0.131.
        // Slewing must keep transition well below any step-discontinuity click.
        assert!(
            max_step_delta < 0.25,
            "detected zipper spike during abrupt pose jump: max_step_delta = {max_step_delta:.4}"
        );
    }

    #[test]
    fn stage_handles_non_finite_inputs_and_reset() {
        let mic = VirtualMic::new(MicPattern::Omni, MicPose::front(1.0));
        let mut stage = DirectivityStage::new(48_000.0, DirectivityProfile::violin_plate(), mic, mic);
        let (l1, r1) = stage.process_sample(f64::NAN);
        let (l2, r2) = stage.process_sample(f64::INFINITY);
        assert!(l1.is_finite() && r1.is_finite() && l2.is_finite() && r2.is_finite());

        stage.reset();
        let (l3, r3) = stage.process_sample(0.0);
        assert_eq!(l3, 0.0);
        assert_eq!(r3, 0.0);
    }

    #[test]
    fn bessel_j1_matches_known_values() {
        assert!((bessel_j1(0.0) - 0.0).abs() < 1e-12);
        assert!((bessel_j1(1.0) - 0.4400505857).abs() < 1e-6);
        assert!((bessel_j1(3.83170597) - 0.0).abs() < 1e-5);
        assert!((bessel_j1(10.0) - 0.0434727462).abs() < 1e-6);
    }
}
