//! Non-note physical modeling engine (`non_note`).
//!
//! Synthesizes the five acoustic classes of non-pitched / quasi-pitched
//! performance artifacts that separate physical instruments from sterile
//! oscillators:
//!
//! - **Class I — Interstitial / Mechanical:** breath intakes, bore-colored
//!   key/pad/valve clicks, wound-string finger slides, wood/key-bed taps, and
//!   piano damper-lift whooshes.
//! - **Class II — Harmonic-Synchronous Residual:** broadband/pink turbulence
//!   amplitude-modulated by fundamental phase `f0_phase` (creating natural
//!   sideband velvet, rosin grain, and reed/lip aperture hiss).
//! - **Class III — Micro-Transient Excitation:** velocity- and gesture-coupled
//!   sub-threshold noise bursts folded into the mechanical and residual layers.
//! - **Class IV — Body/Bore-Coupled Injection:** `NonNoteSample::resonator_in`
//!   exposes the portion of mechanical/turbulent energy meant to be injected
//!   directly into an instrument's waveguide bore, string, or modal body.
//! - **Class V — Inflection-Coupled Envelopes:** `swell_foreshadow` leads
//!   rising dynamics while `taper_air_tail` lingers 40–150 ms as harmonics
//!   fade out on *pp* diminuendos and note-offs.
//!
//! Zero external dependencies, deterministic per seed, no heap allocations in
//! `tick`, and strictly finite (zero-NaN) output.

use std::f64::consts::PI;

use crate::dsp::{Biquad, PinkNoise, Rng, TWO_PI};

/// Instrument family profile governing filter tunings, gain ratios, and
/// release-air time constants.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum NonNoteProfile {
    BowedString,
    PluckedString,
    Brass,
    Reed,
    Flute,
    Piano,
}

/// Per-sample output from [`NonNoteEngine::tick`].
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct NonNoteSample {
    /// Energy meant to be injected directly into the instrument's physical
    /// bore, string, or body resonator (Class IV coupling).
    pub resonator_in: f64,
    /// Direct mechanical/air radiation mixed softly into the dry output.
    pub direct_out: f64,
    /// Isolated inflection-coupled taper-air component (Class V).
    pub taper_air: f64,
}

#[derive(Clone, Copy)]
struct ProfileSpec {
    breath_gain: f64,
    breath_hz: f64,
    breath_q: f64,
    bore_q: f64,
    bore_res_share: f64,
    tap_hz: f64,
    tap_q: f64,
    residual_hz: f64,
    residual_q: f64,
    residual_gain: f64,
    residual_h2_weight: f64,
    taper_air_hz: f64,
    taper_air_q: f64,
    taper_tau_sec: f64,
}

impl NonNoteProfile {
    #[inline]
    fn spec(self) -> ProfileSpec {
        match self {
            NonNoteProfile::BowedString => ProfileSpec {
                breath_gain: 0.14,
                breath_hz: 900.0,
                breath_q: 1.0,
                bore_q: 3.5,
                bore_res_share: 0.65,
                tap_hz: 320.0,
                tap_q: 3.2,
                residual_hz: 3200.0,
                residual_q: 1.2,
                residual_gain: 0.16,
                residual_h2_weight: 0.12,
                taper_air_hz: 2400.0,
                taper_air_q: 0.9,
                taper_tau_sec: 0.085,
            },
            NonNoteProfile::PluckedString => ProfileSpec {
                breath_gain: 0.05,
                breath_hz: 850.0,
                breath_q: 1.0,
                bore_q: 3.2,
                bore_res_share: 0.70,
                tap_hz: 260.0,
                tap_q: 3.4,
                residual_hz: 2800.0,
                residual_q: 1.1,
                residual_gain: 0.10,
                residual_h2_weight: 0.08,
                taper_air_hz: 1900.0,
                taper_air_q: 0.85,
                taper_tau_sec: 0.055,
            },
            NonNoteProfile::Brass => ProfileSpec {
                breath_gain: 0.88,
                breath_hz: 760.0,
                breath_q: 1.05,
                bore_q: 5.5,
                bore_res_share: 0.80,
                tap_hz: 210.0,
                tap_q: 2.8,
                residual_hz: 1450.0,
                residual_q: 1.15,
                residual_gain: 0.18,
                residual_h2_weight: 0.14,
                taper_air_hz: 1200.0,
                taper_air_q: 0.95,
                taper_tau_sec: 0.110,
            },
            NonNoteProfile::Reed => ProfileSpec {
                breath_gain: 0.92,
                breath_hz: 980.0,
                breath_q: 1.15,
                bore_q: 6.2,
                bore_res_share: 0.82,
                tap_hz: 240.0,
                tap_q: 3.0,
                residual_hz: 2150.0,
                residual_q: 1.25,
                residual_gain: 0.17,
                residual_h2_weight: 0.12,
                taper_air_hz: 1750.0,
                taper_air_q: 1.0,
                taper_tau_sec: 0.095,
            },
            NonNoteProfile::Flute => ProfileSpec {
                breath_gain: 1.0,
                breath_hz: 1280.0,
                breath_q: 1.0,
                bore_q: 6.5,
                bore_res_share: 0.85,
                tap_hz: 280.0,
                tap_q: 3.1,
                residual_hz: 2700.0,
                residual_q: 0.95,
                residual_gain: 0.22,
                residual_h2_weight: 0.24,
                taper_air_hz: 2300.0,
                taper_air_q: 0.85,
                taper_tau_sec: 0.130,
            },
            NonNoteProfile::Piano => ProfileSpec {
                breath_gain: 0.04,
                breath_hz: 700.0,
                breath_q: 0.9,
                bore_q: 3.0,
                bore_res_share: 0.72,
                tap_hz: 145.0,
                tap_q: 2.6,
                residual_hz: 1650.0,
                residual_q: 1.0,
                residual_gain: 0.09,
                residual_h2_weight: 0.08,
                taper_air_hz: 1100.0,
                taper_air_q: 0.85,
                taper_tau_sec: 0.068,
            },
        }
    }
}

#[inline]
fn sanitize(x: f64) -> f64 {
    if x.is_finite() {
        x
    } else {
        0.0
    }
}

/// Real-time safe non-note physical modeling engine.
#[derive(Clone)]
pub struct NonNoteEngine {
    profile: NonNoteProfile,
    fs: f64,
    dt: f64,
    rng: Rng,
    pink: PinkNoise,

    // Class I — Breath intake (120–280 ms)
    breath_t: f64,
    breath_dur: f64,
    breath_amp: f64,
    breath_bp: Biquad,
    breath_lp: Biquad,

    // Class I — Bore-tuned key/pad/valve click (6–14 ms)
    bore_t: f64,
    bore_dur: f64,
    bore_amp: f64,
    bore_bp: Biquad,
    bore_thump_lp: Biquad,

    // Class I — Wound-string finger slide zip (25–75 ms, 1.8–4.2 kHz sweep)
    slide_t: f64,
    slide_dur: f64,
    slide_amp: f64,
    slide_f_start: f64,
    slide_f_end: f64,
    slide_q: f64,
    slide_coil_phase: f64,
    slide_coil_hz: f64,
    slide_bp: Biquad,

    // Class I — Damped wood/fingerboard/key-bed tap (8–18 ms)
    tap_t: f64,
    tap_dur: f64,
    tap_amp: f64,
    tap_bp: Biquad,
    tap_hi_bp: Biquad,

    // Class I — Piano damper-lift / felt whoosh (55–160 ms)
    damper_t: f64,
    damper_dur: f64,
    damper_amp: f64,
    damper_bp: Biquad,
    damper_felt_bp: Biquad,

    // Class II — Harmonic-synchronous residual filter
    residual_bp: Biquad,

    // Class V — Inflection-coupled envelopes & taper-air filter
    env_fast: f64,
    env_slow: f64,
    swell_env: f64,
    taper_env: f64,
    taper_air_bp: Biquad,
}

impl NonNoteEngine {
    /// Create a new deterministic [`NonNoteEngine`] for `profile` at `sample_rate`.
    pub fn new(profile: NonNoteProfile, sample_rate: f64, seed: u64) -> Self {
        let fs = if sample_rate.is_finite() {
            sample_rate.max(8_000.0)
        } else {
            48_000.0
        };
        let dt = 1.0 / fs;
        let spec = profile.spec();
        let pink_seed = seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ 0xA5A5_5A5A_F0F0_0F0F;

        Self {
            profile,
            fs,
            dt,
            rng: Rng::new(seed),
            pink: PinkNoise::new(pink_seed),

            breath_t: 0.0,
            breath_dur: 0.0,
            breath_amp: 0.0,
            breath_bp: Biquad::bandpass_peak(fs, spec.breath_hz, spec.breath_q),
            breath_lp: Biquad::lowpass(fs, (spec.breath_hz * 2.6).min(fs * 0.42), 0.707),

            bore_t: 0.0,
            bore_dur: 0.0,
            bore_amp: 0.0,
            bore_bp: Biquad::bandpass_peak(fs, 440.0, spec.bore_q),
            bore_thump_lp: Biquad::lowpass(fs, 190.0, 0.8),

            slide_t: 0.0,
            slide_dur: 0.0,
            slide_amp: 0.0,
            slide_f_start: 1850.0,
            slide_f_end: 4100.0,
            slide_q: 7.5,
            slide_coil_phase: 0.0,
            slide_coil_hz: 120.0,
            slide_bp: Biquad::bandpass_peak(fs, 2600.0, 7.5),

            tap_t: 0.0,
            tap_dur: 0.0,
            tap_amp: 0.0,
            tap_bp: Biquad::bandpass_peak(fs, spec.tap_hz, spec.tap_q),
            tap_hi_bp: Biquad::bandpass_peak(fs, 1350.0, 2.2),

            damper_t: 0.0,
            damper_dur: 0.0,
            damper_amp: 0.0,
            damper_bp: Biquad::bandpass_peak(fs, 420.0, 1.1),
            damper_felt_bp: Biquad::bandpass_peak(fs, 1850.0, 1.4),

            residual_bp: Biquad::bandpass_peak(fs, spec.residual_hz, spec.residual_q),

            env_fast: 0.0,
            env_slow: 0.0,
            swell_env: 0.0,
            taper_env: 0.0,
            taper_air_bp: Biquad::bandpass_peak(fs, spec.taper_air_hz, spec.taper_air_q),
        }
    }

    /// Current instrument profile.
    #[inline]
    pub fn profile(&self) -> NonNoteProfile {
        self.profile
    }

    /// Switch instrument profile in place without allocating.
    pub fn set_profile(&mut self, profile: NonNoteProfile) {
        self.profile = profile;
        let spec = profile.spec();
        self.breath_bp
            .set_coeffs_from(Biquad::bandpass_peak(self.fs, spec.breath_hz, spec.breath_q));
        self.breath_lp.set_coeffs_from(Biquad::lowpass(
            self.fs,
            (spec.breath_hz * 2.6).min(self.fs * 0.42),
            0.707,
        ));
        self.tap_bp
            .set_coeffs_from(Biquad::bandpass_peak(self.fs, spec.tap_hz, spec.tap_q));
        self.residual_bp.set_coeffs_from(Biquad::bandpass_peak(
            self.fs,
            spec.residual_hz,
            spec.residual_q,
        ));
        self.taper_air_bp.set_coeffs_from(Biquad::bandpass_peak(
            self.fs,
            spec.taper_air_hz,
            spec.taper_air_q,
        ));
    }

    /// Reset all active transients, filter memories, and inflection envelopes.
    pub fn reset(&mut self) {
        self.breath_dur = 0.0;
        self.breath_t = 0.0;
        self.breath_amp = 0.0;
        self.breath_bp.reset();
        self.breath_lp.reset();

        self.bore_dur = 0.0;
        self.bore_t = 0.0;
        self.bore_amp = 0.0;
        self.bore_bp.reset();
        self.bore_thump_lp.reset();

        self.slide_dur = 0.0;
        self.slide_t = 0.0;
        self.slide_amp = 0.0;
        self.slide_coil_phase = 0.0;
        self.slide_bp.reset();

        self.tap_dur = 0.0;
        self.tap_t = 0.0;
        self.tap_amp = 0.0;
        self.tap_bp.reset();
        self.tap_hi_bp.reset();

        self.damper_dur = 0.0;
        self.damper_t = 0.0;
        self.damper_amp = 0.0;
        self.damper_bp.reset();
        self.damper_felt_bp.reset();

        self.residual_bp.reset();

        self.env_fast = 0.0;
        self.env_slow = 0.0;
        self.swell_env = 0.0;
        self.taper_env = 0.0;
        self.taper_air_bp.reset();
    }

    /// **Class I:** Trigger a 120–280 ms band-limited breath intake whoosh
    /// (most prominent for winds and brass).
    pub fn trigger_breath_intake(&mut self, gap_sec: f64, intensity: f64) {
        let intensity = sanitize(intensity).clamp(0.0, 1.5);
        if intensity <= 1e-5 {
            return;
        }
        let gap = sanitize(gap_sec).max(0.0);
        let spec = self.profile.spec();

        // Map phrase gap into 120–280 ms inhale duration with subtle organic jitter.
        let gap_norm = ((gap - 0.08) / 1.12).clamp(0.0, 1.0);
        let jitter = 1.0 + 0.06 * self.rng.next_bipolar();
        self.breath_dur = ((0.120 + 0.160 * gap_norm) * jitter).clamp(0.120, 0.280);
        self.breath_t = 0.0;
        self.breath_amp = intensity * spec.breath_gain * 0.32;

        let f_center = (spec.breath_hz * (1.0 + 0.08 * self.rng.next_bipolar()))
            .clamp(220.0, self.fs * 0.38);
        self.breath_bp
            .set_coeffs_from(Biquad::bandpass_peak(self.fs, f_center, spec.breath_q));
        self.breath_lp.set_coeffs_from(Biquad::lowpass(
            self.fs,
            (f_center * 2.5).clamp(600.0, self.fs * 0.42),
            0.707,
        ));
    }

    /// **Class I / IV:** Trigger a 6–14 ms key/pad/valve thump filtered by a
    /// resonant bandpass tuned to `note_hz` (bore-colored).
    pub fn trigger_bore_click(&mut self, note_hz: f64, velocity: f64) {
        let vel = sanitize(velocity).clamp(0.0, 1.5);
        if vel <= 1e-5 {
            return;
        }
        let spec = self.profile.spec();
        let f_bore = sanitize(note_hz).clamp(55.0, self.fs * 0.42);
        let vel_norm = vel.clamp(0.0, 1.0);

        // Faster action -> crisper 6 ms click; softer action -> 14 ms pad thump.
        let jitter = 1.0 + 0.05 * self.rng.next_bipolar();
        self.bore_dur = ((0.014 - 0.008 * vel_norm) * jitter).clamp(0.006, 0.014);
        self.bore_t = 0.0;
        self.bore_amp = (0.12 + 0.26 * vel_norm) * vel.max(0.25).min(1.5);

        self.bore_bp.reset();
        self.bore_bp
            .set_coeffs_from(Biquad::bandpass_peak(self.fs, f_bore, spec.bore_q));
        self.bore_thump_lp.reset();
    }

    /// **Class I:** Trigger a 25–75 ms wound-string finger slide zip
    /// (high-Q sweeping bandpass ~1.8–4.2 kHz) when `semitone_leap.abs() >= 2.0`.
    pub fn trigger_finger_slide(&mut self, semitone_leap: f64, velocity: f64) {
        let leap = sanitize(semitone_leap);
        let abs_leap = leap.abs();
        if abs_leap < 2.0 {
            return;
        }
        let vel = sanitize(velocity).clamp(0.0, 1.5);
        if vel <= 1e-5 {
            return;
        }

        let leap_norm = ((abs_leap - 2.0) / 10.0).clamp(0.0, 1.0);
        let jitter = 1.0 + 0.05 * self.rng.next_bipolar();
        self.slide_dur = ((0.025 + 0.050 * leap_norm) * jitter).clamp(0.025, 0.075);
        self.slide_t = 0.0;
        self.slide_amp = (0.14 + 0.22 * vel.clamp(0.0, 1.0)) * (0.75 + 0.25 * leap_norm);

        let f_lo = (1850.0 + 180.0 * self.rng.next_unipolar()).min(self.fs * 0.40);
        let f_hi = (3850.0 + 320.0 * self.rng.next_unipolar()).min(self.fs * 0.44);
        if leap >= 0.0 {
            self.slide_f_start = f_lo;
            self.slide_f_end = f_hi;
        } else {
            self.slide_f_start = f_hi;
            self.slide_f_end = f_lo;
        }
        self.slide_q = 6.5 + 2.0 * self.rng.next_unipolar();
        self.slide_coil_phase = 0.0;
        self.slide_coil_hz = 95.0 + 65.0 * leap_norm;

        self.slide_bp.reset();
        self.slide_bp.set_coeffs_from(Biquad::bandpass_peak(
            self.fs,
            self.slide_f_start,
            self.slide_q,
        ));
    }

    /// **Class I:** Trigger an 8–18 ms damped wood/fingerboard tap or piano
    /// key-bed knock.
    pub fn trigger_body_tap(&mut self, velocity: f64) {
        let vel = sanitize(velocity).clamp(0.0, 1.5);
        if vel <= 1e-5 {
            return;
        }
        let spec = self.profile.spec();
        let vel_norm = vel.clamp(0.0, 1.0);
        let jitter = 1.0 + 0.06 * self.rng.next_bipolar();
        self.tap_dur = ((0.018 - 0.010 * vel_norm) * jitter).clamp(0.008, 0.018);
        self.tap_t = 0.0;
        self.tap_amp = (0.10 + 0.25 * vel_norm) * vel.max(0.2).min(1.5);

        let f_wood = (spec.tap_hz * (1.0 + 0.09 * self.rng.next_bipolar()))
            .clamp(70.0, self.fs * 0.38);
        self.tap_bp.reset();
        self.tap_bp
            .set_coeffs_from(Biquad::bandpass_peak(self.fs, f_wood, spec.tap_q));
        self.tap_hi_bp.reset();
    }

    /// **Class I:** Trigger a piano damper-lift / felt-off-strings whoosh.
    pub fn trigger_damper_whoosh(&mut self, pedal_speed: f64) {
        let speed = sanitize(pedal_speed).clamp(0.0, 1.5);
        if speed <= 1e-4 {
            return;
        }
        let speed_norm = speed.clamp(0.0, 1.0);
        let jitter = 1.0 + 0.06 * self.rng.next_bipolar();
        self.damper_dur = ((0.160 - 0.105 * speed_norm) * jitter).clamp(0.055, 0.160);
        self.damper_t = 0.0;
        self.damper_amp = 0.12 + 0.26 * speed_norm;

        let f_body = (340.0 + 220.0 * speed_norm + 40.0 * self.rng.next_bipolar())
            .clamp(120.0, self.fs * 0.35);
        self.damper_bp
            .set_coeffs_from(Biquad::bandpass_peak(self.fs, f_body, 1.15));
        self.damper_felt_bp.set_coeffs_from(Biquad::bandpass_peak(
            self.fs,
            (1500.0 + 600.0 * speed_norm).min(self.fs * 0.42),
            1.35,
        ));
    }

    /// **Class II:** Harmonic-synchronous residual turbulence amplitude-modulated
    /// by `f0_phase` (in radians), creating natural sideband velvet, rosin grain,
    /// and reed/lip/labium aperture noise.
    #[inline]
    pub fn sync_residual(&mut self, f0_phase: f64, drive: f64) -> f64 {
        let drive = sanitize(drive).clamp(0.0, 2.0);
        if drive <= 1e-6 {
            return 0.0;
        }
        let phase = sanitize(f0_phase);
        let spec = self.profile.spec();

        let turb = 0.65 * self.pink.next() + 0.35 * self.rng.next_bipolar();
        let shaped = self.residual_bp.process(turb);

        // Positive-biased harmonic AM creates baseband + +/-f0 and +/-2f0 sidebands.
        let h2 = spec.residual_h2_weight;
        let am = (0.58 + (0.42 - h2) * phase.sin() + h2 * (2.0 * phase).cos()).max(0.05);
        sanitize(shaped * am * drive * spec.residual_gain)
    }

    /// **Class V:** Advance inflection-coupled envelopes by `dt` seconds.
    ///
    /// Returns `(swell_foreshadow, taper_air_tail)`:
    /// - `swell_foreshadow` leads rising dynamics (crescendos and note onsets).
    /// - `taper_air_tail` lingers 40–150 ms as harmonics fade out on *pp* or note-off.
    #[inline]
    pub fn step_inflection(&mut self, dt: f64, target_env: f64, sounding: bool) -> (f64, f64) {
        let dt = sanitize(dt).clamp(1e-7, 0.1);
        let target = if sounding {
            sanitize(target_env).clamp(0.0, 1.5)
        } else {
            0.0
        };
        let spec = self.profile.spec();

        // Fast vs slow dynamic followers to detect rising inflection.
        let a_fast = 1.0 - (-dt / 0.010).exp();
        let a_slow = 1.0 - (-dt / 0.055).exp();
        self.env_fast += a_fast * (target - self.env_fast);
        self.env_slow += a_slow * (target - self.env_slow);

        // Swell foreshadow leads rising dynamics and relaxes smoothly once steady.
        let rising_lead = ((self.env_fast - self.env_slow).max(0.0) * 2.4).clamp(0.0, 1.0);
        let swell_tau = if rising_lead > self.swell_env {
            0.008
        } else {
            0.032
        };
        let a_swell = 1.0 - (-dt / swell_tau).exp();
        self.swell_env += a_swell * (rising_lead - self.swell_env);

        // Taper air tail follows attacks quickly and decays slowly (40–150 ms)
        // so breath/bow-hair air lingers as harmonics drop on pp or note-off.
        let taper_tau = if target > self.taper_env {
            0.015
        } else {
            spec.taper_tau_sec
        };
        let a_taper = 1.0 - (-dt / taper_tau).exp();
        self.taper_env += a_taper * (target - self.taper_env);

        // Excess slow-air energy relative to the fast harmonic envelope.
        let taper_air_tail = (self.taper_env - self.env_fast * 0.85).clamp(0.0, 1.0);

        (sanitize(self.swell_env.clamp(0.0, 1.0)), sanitize(taper_air_tail))
    }

    /// Advance all non-note classes by one audio sample and return
    /// [`NonNoteSample`] for bore/body injection (`resonator_in`), direct mix
    /// (`direct_out`), and isolated taper air (`taper_air`).
    #[inline]
    pub fn tick(
        &mut self,
        f0_phase: f64,
        target_env: f64,
        sounding: bool,
        amount: f64,
    ) -> NonNoteSample {
        let amount = sanitize(amount).clamp(0.0, 2.0);
        let dt = self.dt;
        let spec = self.profile.spec();

        // Class V — Inflection-coupled envelopes
        let (swell_foreshadow, taper_air_tail) = self.step_inflection(dt, target_env, sounding);

        // Class II — Harmonic-synchronous residual
        let env_clamped = sanitize(target_env).clamp(0.0, 1.5);
        let res_drive = if sounding {
            (env_clamped * 0.65 + swell_foreshadow * 0.75).clamp(0.0, 1.5)
        } else {
            (self.env_fast * 0.35).clamp(0.0, 1.0)
        };
        let sync_res = self.sync_residual(f0_phase, res_drive);

        // Taper air audio (Class V audio realization)
        let taper_air_raw = if taper_air_tail > 1e-6 {
            let n = 0.70 * self.pink.next() + 0.30 * self.rng.next_bipolar();
            self.taper_air_bp.process(n) * taper_air_tail * 0.24
        } else {
            0.0
        };

        // Class I.1 — Breath intake whoosh
        let breath_sig = if self.breath_dur > 0.0 && self.breath_t < self.breath_dur {
            let u = (self.breath_t / self.breath_dur).clamp(0.0, 1.0);
            let env = (PI * u.powf(0.75)).sin().max(0.0).powf(1.3);
            let n = 0.60 * self.pink.next() + 0.40 * self.rng.next_bipolar();
            let filtered = self.breath_lp.process(self.breath_bp.process(n));
            self.breath_t += dt;
            if self.breath_t >= self.breath_dur {
                self.breath_dur = 0.0;
            }
            filtered * env * self.breath_amp
        } else {
            0.0
        };

        // Class I.2 — Bore-colored key/pad/valve click
        let bore_sig = if self.bore_dur > 0.0 && self.bore_t < self.bore_dur {
            let u = (self.bore_t / self.bore_dur).clamp(0.0, 1.0);
            let attack = (u / 0.06).min(1.0);
            let decay = (-4.5 * u).exp();
            let env = attack * decay;
            // Zero-mean mechanical strike pulse + micro-noise excites the bore resonator cleanly at all pitches.
            let pulse = if u < 0.18 {
                (TWO_PI * (u / 0.18)).sin() * 0.85
            } else {
                0.0
            };
            let noise_exc = (0.70 * self.rng.next_bipolar() + 0.30 * self.pink.next()) * env * 0.65;
            let exc = pulse + noise_exc;
            let bore_res = self.bore_bp.process(exc);
            let pad_thump = self.bore_thump_lp.process(noise_exc) * 0.10;
            self.bore_t += dt;
            if self.bore_t >= self.bore_dur {
                self.bore_dur = 0.0;
            }
            (bore_res * 1.8 + pad_thump) * self.bore_amp
        } else {
            0.0
        };

        // Class I.3 — Wound-string finger slide zip (sweeping high-Q bandpass)
        let slide_sig = if self.slide_dur > 0.0 && self.slide_t < self.slide_dur {
            let u = (self.slide_t / self.slide_dur).clamp(0.0, 1.0);
            let f_now = self.slide_f_start + (self.slide_f_end - self.slide_f_start) * u;
            self.slide_bp.set_coeffs_from(Biquad::bandpass_peak(
                self.fs,
                f_now,
                self.slide_q,
            ));

            self.slide_coil_phase += TWO_PI * self.slide_coil_hz * dt;
            if self.slide_coil_phase >= TWO_PI {
                self.slide_coil_phase -= TWO_PI;
            }
            let coil_am = 0.72 + 0.28 * self.slide_coil_phase.sin();
            let env = (PI * u).sin().max(0.0).powf(0.85);
            let n = 0.55 * self.rng.next_bipolar() + 0.45 * self.pink.next();
            let zipped = self.slide_bp.process(n) * env * coil_am * self.slide_amp;
            self.slide_t += dt;
            if self.slide_t >= self.slide_dur {
                self.slide_dur = 0.0;
            }
            zipped
        } else {
            0.0
        };

        // Class I.4 — Damped wood/fingerboard/key-bed tap
        let tap_sig = if self.tap_dur > 0.0 && self.tap_t < self.tap_dur {
            let u = (self.tap_t / self.tap_dur).clamp(0.0, 1.0);
            let attack = (u / 0.08).min(1.0);
            let env = attack * (-5.0 * u).exp();
            let pulse = if u < 0.22 {
                (PI * (u / 0.22)).sin() * 0.90
            } else {
                0.0
            };
            let exc = pulse + (0.60 * self.rng.next_bipolar() + 0.40 * self.pink.next()) * env * 0.55;
            let body = self.tap_bp.process(exc);
            let knock = self.tap_hi_bp.process(exc) * 0.28;
            self.tap_t += dt;
            if self.tap_t >= self.tap_dur {
                self.tap_dur = 0.0;
            }
            (body * 1.6 + knock) * self.tap_amp
        } else {
            0.0
        };

        // Class I.5 — Piano damper-lift / felt whoosh
        let damper_sig = if self.damper_dur > 0.0 && self.damper_t < self.damper_dur {
            let u = (self.damper_t / self.damper_dur).clamp(0.0, 1.0);
            let env = (PI * u.powf(0.7)).sin().max(0.0).powf(1.25);
            let n = 0.75 * self.pink.next() + 0.25 * self.rng.next_bipolar();
            let body = self.damper_bp.process(n);
            let felt = self.damper_felt_bp.process(n) * 0.35;
            self.damper_t += dt;
            if self.damper_t >= self.damper_dur {
                self.damper_dur = 0.0;
            }
            (body + felt) * env * self.damper_amp
        } else {
            0.0
        };

        if amount <= 0.0 {
            return NonNoteSample::default();
        }

        // Class IV routing: split into physical body/bore excitation vs direct radiation.
        let bore_res = bore_sig * spec.bore_res_share;
        let bore_dir = bore_sig * (1.0 - spec.bore_res_share * 0.55);

        let resonator_in = (bore_res
            + tap_sig * 0.65
            + damper_sig * 0.55
            + slide_sig * 0.45
            + sync_res * 0.55
            + breath_sig * 0.15)
            * amount;

        let direct_out = (breath_sig * 0.90
            + bore_dir * 0.55
            + slide_sig * 0.85
            + tap_sig * 0.60
            + damper_sig * 0.80
            + sync_res * 0.70
            + taper_air_raw)
            * amount;

        let taper_air = taper_air_raw * amount;

        NonNoteSample {
            resonator_in: sanitize(resonator_in),
            direct_out: sanitize(direct_out),
            taper_air: sanitize(taper_air),
        }
    }
}

/// Acoustic environment profile for [`AcousticSpaceFloor`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SpaceFloorProfile {
    /// Quiet indoor studio or concert hall air bed (warm 40–260 Hz room tone).
    IndoorRoom,
    /// Outdoor open-air breeze bed (richer 40–320 Hz air floor with slow organic drift).
    OutdoorAir,
}

#[derive(Clone, Copy)]
struct SpaceFloorSpec {
    hp_hz: f64,
    lp_hz: f64,
    brown_mix: f64,
    max_gain: f64,
    drift_depth: f64,
    drift_hz: f64,
}

impl SpaceFloorProfile {
    #[inline]
    fn spec(self) -> SpaceFloorSpec {
        match self {
            // Calibrated so normalized level = 1.0 stays strictly < -42 dBFS RMS
            // while concentrating spectral energy in 40–260 Hz (indoor room tone).
            SpaceFloorProfile::IndoorRoom => SpaceFloorSpec {
                hp_hz: 38.0,
                lp_hz: 260.0,
                brown_mix: 0.55,
                max_gain: 0.012,
                drift_depth: 0.08,
                drift_hz: 0.22,
            },
            // Outdoor air bed: warmer 40–320 Hz breeze with gentle slow swell drift,
            // still strictly bounded < -42 dBFS RMS at full level = 1.0.
            SpaceFloorProfile::OutdoorAir => SpaceFloorSpec {
                hp_hz: 36.0,
                lp_hz: 320.0,
                brown_mix: 0.68,
                max_gain: 0.014,
                drift_depth: 0.18,
                drift_hz: 0.31,
            },
        }
    }
}

/// Single-channel zero-allocation brown/pink 40–320 Hz air-floor filter bank.
#[derive(Clone)]
struct AirFloorChannel {
    rng: Rng,
    pink: PinkNoise,
    brown_state: f64,
    brown_leak: f64,
    hp: Biquad,
    lp1: Biquad,
    lp2: Biquad,
}

impl AirFloorChannel {
    fn new(fs: f64, spec: SpaceFloorSpec, seed: u64) -> Self {
        let pink_seed = seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ 0x517C_C1B7_2722_0A95;
        let brown_leak = (-TWO_PI * 22.0 / fs).exp().clamp(0.90, 0.9998);
        Self {
            rng: Rng::new(seed),
            pink: PinkNoise::new(pink_seed),
            brown_state: 0.0,
            brown_leak,
            hp: Biquad::highpass(fs, spec.hp_hz, 0.7071),
            lp1: Biquad::lowpass(fs, spec.lp_hz, 0.7071),
            lp2: Biquad::lowpass(fs, spec.lp_hz, 0.7071),
        }
    }

    fn set_spec(&mut self, fs: f64, spec: SpaceFloorSpec) {
        self.hp
            .set_coeffs_from(Biquad::highpass(fs, spec.hp_hz, 0.7071));
        self.lp1
            .set_coeffs_from(Biquad::lowpass(fs, spec.lp_hz, 0.7071));
        self.lp2
            .set_coeffs_from(Biquad::lowpass(fs, spec.lp_hz, 0.7071));
    }

    fn reset(&mut self) {
        self.brown_state = 0.0;
        self.hp.reset();
        self.lp1.reset();
        self.lp2.reset();
    }

    #[inline]
    fn next(&mut self, brown_mix: f64) -> f64 {
        let white = self.rng.next_bipolar();
        // Leaky brownian integrator (1/f^2 rolloff) scaled to match pink variance.
        self.brown_state = self.brown_state * self.brown_leak + white * (1.0 - self.brown_leak) * 6.0;
        let pink = self.pink.next();
        let raw = brown_mix * self.brown_state + (1.0 - brown_mix) * pink;
        let y = self.lp2.process(self.lp1.process(self.hp.process(raw)));
        sanitize(y)
    }
}

/// Zero-heap-allocation continuous physical acoustic space air-floor helper.
///
/// Synthesizes subtle brown/pink indoor room tone or outdoor air-bed noise
/// shaped across `40–320 Hz`. Strictly deterministic per seed, bounded below
/// `-42 dBFS` RMS at maximum level, defaults to `level = 0.0` (exact zero
/// output when disabled so existing dry renders stay bit-identical), and uses
/// exponential gain smoothing (~35 ms) for click-free fade-in/out.
#[derive(Clone)]
pub struct AcousticSpaceFloor {
    profile: SpaceFloorProfile,
    fs: f64,
    dt: f64,
    target_level: f64,
    cur_gain: f64,
    gain_alpha: f64,
    drift_phase: f64,
    left: AirFloorChannel,
    right: AirFloorChannel,
}

impl AcousticSpaceFloor {
    /// Absolute hard safety ceiling per sample (well above -42 dBFS RMS, prevents spikes).
    const HARD_PEAK_CLAMP: f64 = 0.025;

    /// Create a new deterministic [`AcousticSpaceFloor`] at `sample_rate` with
    /// default gain `0.0` (disabled).
    pub fn new(profile: SpaceFloorProfile, sample_rate: f64, seed: u64) -> Self {
        let fs = if sample_rate.is_finite() {
            sample_rate.max(8_000.0)
        } else {
            48_000.0
        };
        let dt = 1.0 / fs;
        let spec = profile.spec();
        let gain_alpha = 1.0 - (-dt / 0.035).exp();
        let right_seed = seed.wrapping_mul(0xD1B5_4A32_D192_ED03) ^ 0x94D0_49BB_1331_11EB;

        Self {
            profile,
            fs,
            dt,
            target_level: 0.0,
            cur_gain: 0.0,
            gain_alpha,
            drift_phase: 0.0,
            left: AirFloorChannel::new(fs, spec, seed),
            right: AirFloorChannel::new(fs, spec, right_seed),
        }
    }

    /// Current acoustic space profile.
    #[inline]
    pub fn profile(&self) -> SpaceFloorProfile {
        self.profile
    }

    /// Switch profile in place without heap allocations or filter clicks.
    pub fn set_profile(&mut self, profile: SpaceFloorProfile) {
        self.profile = profile;
        let spec = profile.spec();
        self.left.set_spec(self.fs, spec);
        self.right.set_spec(self.fs, spec);
    }

    /// Set normalized air-floor level in `[0.0, 1.0]` (`0.0` disables and smoothly
    /// fades out to exact zero; `1.0` stays strictly below `-42 dBFS` RMS).
    #[inline]
    pub fn set_level(&mut self, level: f64) {
        self.target_level = sanitize(level).clamp(0.0, 1.0);
    }

    /// Current target normalized level in `[0.0, 1.0]`.
    #[inline]
    pub fn level(&self) -> f64 {
        self.target_level
    }

    /// Reset internal filter memories and fade gain to zero without allocating.
    pub fn reset(&mut self) {
        self.cur_gain = 0.0;
        self.drift_phase = 0.0;
        self.left.reset();
        self.right.reset();
    }

    /// Advance one sample and return a softly decorrelated stereo `(left, right)` pair.
    ///
    /// Returns exact `(0.0, 0.0)` when disabled (`level == 0.0`) and faded out.
    #[inline]
    pub fn tick_stereo(&mut self) -> (f64, f64) {
        let spec = self.profile.spec();
        let target_gain = self.target_level * spec.max_gain;

        // Exact zero bypass when disabled and fully faded out.
        if target_gain <= 0.0 && self.cur_gain <= 1e-12 {
            self.cur_gain = 0.0;
            return (0.0, 0.0);
        }

        self.cur_gain += self.gain_alpha * (target_gain - self.cur_gain);
        if target_gain <= 0.0 && self.cur_gain < 1e-12 {
            self.cur_gain = 0.0;
            return (0.0, 0.0);
        }

        self.drift_phase += TWO_PI * spec.drift_hz * self.dt;
        if self.drift_phase >= TWO_PI {
            self.drift_phase -= TWO_PI;
        }
        let drift_mod = 1.0 + spec.drift_depth * self.drift_phase.sin();
        let g = self.cur_gain * drift_mod;

        let nl = self.left.next(spec.brown_mix);
        let nr = self.right.next(spec.brown_mix);
        // Gentle mid/side coherence (natural low-frequency acoustic space correlation)
        let l = (0.78 * nl + 0.22 * nr) * g;
        let r = (0.22 * nl + 0.78 * nr) * g;
        (
            sanitize(l).clamp(-Self::HARD_PEAK_CLAMP, Self::HARD_PEAK_CLAMP),
            sanitize(r).clamp(-Self::HARD_PEAK_CLAMP, Self::HARD_PEAK_CLAMP),
        )
    }

    /// Advance one sample and return a mono air-floor sample.
    #[inline]
    pub fn tick(&mut self) -> f64 {
        let (l, r) = self.tick_stereo();
        0.5 * (l + r)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::dsp::fft_in_place;

    fn rms(xs: &[f64]) -> f64 {
        if xs.is_empty() {
            return 0.0;
        }
        (xs.iter().map(|x| x * x).sum::<f64>() / xs.len() as f64).sqrt()
    }

    fn spectral_centroid_hz(buf: &[f64], fs: f64) -> f64 {
        let n = buf.len().next_power_of_two();
        let mut re = vec![0.0; n];
        let mut im = vec![0.0; n];
        for (i, &s) in buf.iter().enumerate() {
            // Hann window
            let w = 0.5 * (1.0 - (TWO_PI * i as f64 / buf.len() as f64).cos());
            re[i] = s * w;
        }
        fft_in_place(&mut re, &mut im);
        let half = n / 2;
        let mut num = 0.0;
        let mut den = 0.0;
        for k in 1..half {
            let mag2 = re[k] * re[k] + im[k] * im[k];
            let f = k as f64 * fs / n as f64;
            num += f * mag2;
            den += mag2;
        }
        if den > 1e-18 {
            num / den
        } else {
            0.0
        }
    }

    #[test]
    fn breath_intake_duration_and_profile_response() {
        let fs = 48_000.0;
        let mut flute = NonNoteEngine::new(NonNoteProfile::Flute, fs, 42);
        flute.trigger_breath_intake(0.8, 1.0);

        // Duration must be within 120..=280 ms.
        assert!(
            flute.breath_dur >= 0.120 && flute.breath_dur <= 0.280,
            "breath_dur out of range: {}",
            flute.breath_dur
        );

        let mut dir = Vec::with_capacity(19_200); // 400 ms
        for _ in 0..19_200 {
            let s = flute.tick(0.0, 0.0, false, 1.0);
            dir.push(s.direct_out);
        }

        // Active window (first 240 ms) should have clear breath energy, tail (300-400 ms) silent.
        let active_rms = rms(&dir[..11_520]);
        let tail_rms = rms(&dir[14_400..]);
        assert!(
            active_rms > 1e-3,
            "expected audible breath intake, got active_rms={}",
            active_rms
        );
        assert!(
            tail_rms < 1e-6,
            "expected breath intake to finish cleanly by 300 ms, got tail_rms={}",
            tail_rms
        );

        // Wind profile should be noticeably stronger than piano for the same breath trigger.
        let mut piano = NonNoteEngine::new(NonNoteProfile::Piano, fs, 42);
        piano.trigger_breath_intake(0.8, 1.0);
        let mut piano_dir = Vec::with_capacity(11_520);
        for _ in 0..11_520 {
            piano_dir.push(piano.tick(0.0, 0.0, false, 1.0).direct_out);
        }
        assert!(
            active_rms > rms(&piano_dir) * 5.0,
            "Flute breath should dominate Piano breath"
        );
    }

    #[test]
    fn bore_click_is_short_and_tuned_to_note_hz() {
        let fs = 48_000.0;

        // Low note (220 Hz) vs high note (1320 Hz)
        let mut lo = NonNoteEngine::new(NonNoteProfile::Reed, fs, 101);
        lo.trigger_bore_click(220.0, 0.9);
        assert!(
            lo.bore_dur >= 0.006 && lo.bore_dur <= 0.014,
            "bore_dur out of range: {}",
            lo.bore_dur
        );

        let mut hi = NonNoteEngine::new(NonNoteProfile::Reed, fs, 101);
        hi.trigger_bore_click(1320.0, 0.9);

        let n = 1024; // ~21.3 ms
        let mut lo_res = Vec::with_capacity(n);
        let mut hi_res = Vec::with_capacity(n);
        for _ in 0..n {
            lo_res.push(lo.tick(0.0, 0.0, false, 1.0).resonator_in);
            hi_res.push(hi.tick(0.0, 0.0, false, 1.0).resonator_in);
        }

        assert!(rms(&lo_res) > 1e-3, "low bore click too quiet");
        assert!(rms(&hi_res) > 1e-3, "high bore click too quiet");

        let c_lo = spectral_centroid_hz(&lo_res, fs);
        let c_hi = spectral_centroid_hz(&hi_res, fs);
        assert!(
            c_hi > c_lo * 2.5,
            "expected high-note bore click centroid ({c_hi:.1} Hz) >> low-note ({c_lo:.1} Hz)"
        );
    }

    #[test]
    fn finger_slide_threshold_duration_and_sweep() {
        let fs = 48_000.0;

        // Leap < 2 semitones must NOT trigger a slide.
        let mut eng_small = NonNoteEngine::new(NonNoteProfile::PluckedString, fs, 77);
        eng_small.trigger_finger_slide(1.5, 0.9);
        let mut small_energy = 0.0;
        for _ in 0..4800 {
            let s = eng_small.tick(0.0, 0.0, false, 1.0);
            small_energy += s.direct_out * s.direct_out + s.resonator_in * s.resonator_in;
        }
        assert_eq!(
            small_energy, 0.0,
            "leap < 2.0 semitones should not trigger finger slide"
        );

        // Leap >= 2 semitones MUST trigger a 25–75 ms high-Q sweeping zip (1.8–4.2 kHz).
        let mut eng = NonNoteEngine::new(NonNoteProfile::PluckedString, fs, 77);
        eng.trigger_finger_slide(7.0, 0.95);
        assert!(
            eng.slide_dur >= 0.025 && eng.slide_dur <= 0.075,
            "slide_dur out of range: {}",
            eng.slide_dur
        );

        let total_samples = (eng.slide_dur * fs) as usize;
        let mut buf = Vec::with_capacity(total_samples);
        for _ in 0..total_samples {
            buf.push(eng.tick(0.0, 0.0, false, 1.0).direct_out);
        }
        assert!(rms(&buf) > 1e-3, "expected audible finger slide zip");

        // Compare first half vs second half spectral centroid on an upward leap.
        let mid = buf.len() / 2;
        let c_first = spectral_centroid_hz(&buf[..mid], fs);
        let c_second = spectral_centroid_hz(&buf[mid..], fs);
        assert!(
            c_first > 1400.0 && c_second < 4800.0 && c_second > c_first + 350.0,
            "expected upward zip sweep in ~1.8–4.2 kHz: first={c_first:.1} Hz, second={c_second:.1} Hz"
        );
    }

    #[test]
    fn damper_whoosh_and_body_tap_produce_expected_energy() {
        let fs = 48_000.0;
        let mut piano = NonNoteEngine::new(NonNoteProfile::Piano, fs, 303);

        piano.trigger_damper_whoosh(0.8);
        assert!(
            piano.damper_dur >= 0.055 && piano.damper_dur <= 0.160,
            "damper_dur out of range: {}",
            piano.damper_dur
        );

        let mut res_buf = Vec::with_capacity(9600);
        let mut dir_buf = Vec::with_capacity(9600);
        for _ in 0..9600 {
            let s = piano.tick(0.0, 0.0, false, 1.0);
            res_buf.push(s.resonator_in);
            dir_buf.push(s.direct_out);
        }
        assert!(rms(&res_buf) > 1e-3, "damper whoosh should excite resonator_in");
        assert!(rms(&dir_buf) > 1e-3, "damper whoosh should be audible in direct_out");

        // Body / key-bed tap (8–18 ms)
        piano.reset();
        piano.trigger_body_tap(0.85);
        assert!(
            piano.tap_dur >= 0.008 && piano.tap_dur <= 0.018,
            "tap_dur out of range: {}",
            piano.tap_dur
        );
        let mut tap_buf = Vec::with_capacity(1200);
        for _ in 0..1200 {
            tap_buf.push(piano.tick(0.0, 0.0, false, 1.0).resonator_in);
        }
        assert!(rms(&tap_buf) > 1e-3, "body tap should produce transient energy");
    }

    #[test]
    fn inflection_swell_leads_and_taper_air_lingers_on_release() {
        let fs = 48_000.0;
        let dt = 1.0 / fs;
        let mut eng = NonNoteEngine::new(NonNoteProfile::Flute, fs, 555);

        // Rising phase (0 -> 1.0 over 40 ms): swell_foreshadow should rise ahead of steady state.
        let mut peak_swell_rising = 0.0_f64;
        for _ in 0..1920 {
            let (swell, _) = eng.step_inflection(dt, 1.0, true);
            peak_swell_rising = peak_swell_rising.max(swell);
        }
        // Settle at steady state for 300 ms: swell_foreshadow should relax back down.
        let mut steady_swell = 0.0;
        for _ in 0..14_400 {
            let (swell, _) = eng.step_inflection(dt, 1.0, true);
            steady_swell = swell;
        }
        assert!(
            peak_swell_rising > 0.25 && steady_swell < 0.05,
            "swell_foreshadow should lead rising dynamics then settle: peak={peak_swell_rising}, steady={steady_swell}"
        );

        // Note-off: taper_air_tail must linger past 50 ms and still be audible at 100 ms,
        // then decay toward zero by 800 ms.
        let mut tail_at_50ms = 0.0;
        let mut tail_at_100ms = 0.0;
        let mut tail_at_800ms = 0.0;
        for i in 0..38_400 {
            let (_, tail) = eng.step_inflection(dt, 0.0, false);
            if i == 2_400 {
                tail_at_50ms = tail;
            } else if i == 4_800 {
                tail_at_100ms = tail;
            } else if i == 38_399 {
                tail_at_800ms = tail;
            }
        }
        assert!(
            tail_at_50ms > 0.30,
            "taper_air_tail should linger strongly at 50 ms: {}",
            tail_at_50ms
        );
        assert!(
            tail_at_100ms > 0.15 && tail_at_100ms < tail_at_50ms,
            "taper_air_tail should still linger and decay smoothly at 100 ms: {}",
            tail_at_100ms
        );
        assert!(
            tail_at_800ms < 0.02,
            "taper_air_tail should decay cleanly by 800 ms: {}",
            tail_at_800ms
        );
    }

    #[test]
    fn sync_residual_and_zero_nan_stability_across_all_profiles() {
        let profiles = [
            NonNoteProfile::BowedString,
            NonNoteProfile::PluckedString,
            NonNoteProfile::Brass,
            NonNoteProfile::Reed,
            NonNoteProfile::Flute,
            NonNoteProfile::Piano,
        ];

        for &profile in &profiles {
            let fs = 48_000.0;
            let mut a = NonNoteEngine::new(profile, fs, 2026);
            let mut b = NonNoteEngine::new(profile, fs, 2026);

            // Trigger every Class I gesture including hostile edge inputs (NaN / Inf / negative).
            a.trigger_breath_intake(0.5, 0.9);
            b.trigger_breath_intake(0.5, 0.9);
            a.trigger_bore_click(440.0, 0.8);
            b.trigger_bore_click(440.0, 0.8);
            a.trigger_finger_slide(-5.0, 0.85);
            b.trigger_finger_slide(-5.0, 0.85);
            a.trigger_body_tap(0.7);
            b.trigger_body_tap(0.7);
            a.trigger_damper_whoosh(0.6);
            b.trigger_damper_whoosh(0.6);

            let mut phase = 0.0;
            let dphase = TWO_PI * 440.0 / fs;
            let mut res_energy = 0.0;
            for i in 0..4800 {
                let sounding = i < 2400;
                let env = if sounding { 0.85 } else { 0.0 };
                let sa = a.tick(phase, env, sounding, 1.0);
                let sb = b.tick(phase, env, sounding, 1.0);
                assert_eq!(sa, sb, "engine must be deterministic per seed");
                assert!(sa.resonator_in.is_finite());
                assert!(sa.direct_out.is_finite());
                assert!(sa.taper_air.is_finite());
                res_energy += sa.resonator_in * sa.resonator_in;
                phase = (phase + dphase) % TWO_PI;
            }
            assert!(res_energy > 1e-5, "{profile:?} produced silent output");

            // Hostile NaN/Inf inputs must never poison state or return NaN.
            a.trigger_breath_intake(f64::NAN, f64::INFINITY);
            a.trigger_bore_click(f64::NAN, f64::NEG_INFINITY);
            a.trigger_finger_slide(f64::NAN, 1.0);
            a.trigger_body_tap(f64::NAN);
            a.trigger_damper_whoosh(f64::NAN);
            let bad = a.tick(f64::NAN, f64::INFINITY, true, f64::NAN);
            assert!(bad.resonator_in.is_finite());
            assert!(bad.direct_out.is_finite());
            assert!(bad.taper_air.is_finite());
            let r = a.sync_residual(f64::NAN, f64::INFINITY);
            assert!(r.is_finite());
            let (sw, ta) = a.step_inflection(f64::NAN, f64::NAN, true);
            assert!(sw.is_finite() && ta.is_finite());
        }
    }

    fn band_power_db(buf: &[f64], fs: f64, f_lo: f64, f_hi: f64) -> f64 {
        let n = buf.len().next_power_of_two();
        let mut re = vec![0.0; n];
        let mut im = vec![0.0; n];
        for (i, &s) in buf.iter().enumerate() {
            let w = 0.5 * (1.0 - (TWO_PI * i as f64 / buf.len() as f64).cos());
            re[i] = s * w;
        }
        fft_in_place(&mut re, &mut im);
        let half = n / 2;
        let mut sum = 0.0;
        let mut cnt = 0usize;
        for k in 1..half {
            let f = k as f64 * fs / n as f64;
            if f >= f_lo && f <= f_hi {
                sum += re[k] * re[k] + im[k] * im[k];
                cnt += 1;
            }
        }
        let mean_p = if cnt > 0 { sum / cnt as f64 } else { 0.0 };
        10.0 * mean_p.max(1e-30).log10()
    }

    #[test]
    fn acoustic_space_floor_zero_when_disabled_and_deterministic() {
        let fs = 48_000.0;
        for &prof in &[SpaceFloorProfile::IndoorRoom, SpaceFloorProfile::OutdoorAir] {
            let mut floor = AcousticSpaceFloor::new(prof, fs, 2026);
            assert_eq!(floor.level(), 0.0);
            for _ in 0..4800 {
                assert_eq!(floor.tick_stereo(), (0.0, 0.0));
                assert_eq!(floor.tick(), 0.0);
            }

            // Determinism check when enabled
            let mut a = AcousticSpaceFloor::new(prof, fs, 9001);
            let mut b = AcousticSpaceFloor::new(prof, fs, 9001);
            a.set_level(0.85);
            b.set_level(0.85);
            for _ in 0..9600 {
                assert_eq!(a.tick_stereo(), b.tick_stereo(), "must be bit-deterministic");
            }
        }
    }

    #[test]
    fn acoustic_space_floor_bounded_rms_and_warm_spectral_tilt() {
        let fs = 48_000.0;
        for &prof in &[SpaceFloorProfile::IndoorRoom, SpaceFloorProfile::OutdoorAir] {
            let mut floor = AcousticSpaceFloor::new(prof, fs, 4242);
            floor.set_level(1.0);
            // Warm up fade-in (200 ms)
            for _ in 0..9600 {
                let _ = floor.tick_stereo();
            }
            let n = 32_768;
            let mut left = Vec::with_capacity(n);
            let mut right = Vec::with_capacity(n);
            for _ in 0..n {
                let (l, r) = floor.tick_stereo();
                assert!(l.is_finite() && r.is_finite());
                left.push(l);
                right.push(r);
            }
            let rms_l = rms(&left);
            let rms_r = rms(&right);
            let dbfs_l = 20.0 * rms_l.max(1e-12).log10();
            let dbfs_r = 20.0 * rms_r.max(1e-12).log10();
            assert!(
                dbfs_l < -42.0 && dbfs_r < -42.0,
                "{prof:?} exceeded -42 dBFS ceiling: L={dbfs_l:.2} dBFS, R={dbfs_r:.2} dBFS"
            );
            assert!(
                dbfs_l > -80.0 && dbfs_r > -80.0,
                "{prof:?} unexpectedly silent at level=1.0: L={dbfs_l:.2} dBFS, R={dbfs_r:.2} dBFS"
            );

            // Spectral tilt: 80–250 Hz must be significantly warmer than > 2 kHz
            let warm_db = band_power_db(&left, fs, 80.0, 250.0);
            let hi_db = band_power_db(&left, fs, 2000.0, 12000.0);
            assert!(
                warm_db > hi_db + 20.0,
                "{prof:?} not warm enough: 80-250Hz={warm_db:.1} dB vs >2kHz={hi_db:.1} dB"
            );
        }
    }

    #[test]
    fn acoustic_space_floor_smooth_fade_and_zero_nan_under_hostile_inputs() {
        let fs = 48_000.0;
        let mut floor = AcousticSpaceFloor::new(SpaceFloorProfile::OutdoorAir, fs, 777);
        floor.set_level(1.0);
        let mut buf = Vec::with_capacity(48_000);
        // 300 ms fade-in + sustain
        for _ in 0..14_400 {
            buf.push(floor.tick());
        }
        // Switch profile mid-stream and fade out over 700 ms
        floor.set_profile(SpaceFloorProfile::IndoorRoom);
        floor.set_level(0.0);
        for _ in 0..33_600 {
            buf.push(floor.tick());
        }
        // Check click-free second derivative and clean fade-out to exact zero
        let mut max_d2 = 0.0_f64;
        for i in 2..buf.len() {
            let d2 = (buf[i] - 2.0 * buf[i - 1] + buf[i - 2]).abs();
            max_d2 = max_d2.max(d2);
        }
        assert!(max_d2 < 0.005, "unexpected click during fade/profile switch: max_d2={max_d2}");
        // After ~700 ms (20 time constants of 35 ms), output must be well below -120 dBFS
        assert!(
            rms(&buf[buf.len() - 480..]) < 1e-6,
            "fade-out did not settle cleanly to zero"
        );

        // Hostile inputs must never produce NaN or Inf
        let mut hostile = AcousticSpaceFloor::new(SpaceFloorProfile::OutdoorAir, f64::NAN, 0);
        hostile.set_level(f64::INFINITY);
        for _ in 0..256 {
            let (l, r) = hostile.tick_stereo();
            assert!(l.is_finite() && r.is_finite());
        }
        hostile.set_level(f64::NAN);
        hostile.set_level(f64::NEG_INFINITY);
        for _ in 0..256 {
            let s = hostile.tick();
            assert!(s.is_finite());
        }
    }
}
