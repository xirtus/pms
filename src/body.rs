//! Instrument body and room-facing radiation as a bank of modes, plus the
//! sympathetic open strings that the bridge keeps ringing.
//!
//! Every mode is a damped resonance (frequency, Q) that radiates with its own
//! complex strength toward the mid and side of the microphone pair, so the two
//! channels differ per harmonic the way a directional radiator does. The mode
//! tables (`body_modes.rs`) are identified from the bridge-force-to-sound
//! transfer of the reference instruments.

use crate::bowed_string::InstrumentKind;
use crate::dsp::{midi_to_hz, Biquad, DelayLine, OnePole, TWO_PI};

pub const MAX_MODES: usize = 96;

/// One body mode in continuous-time form: impulse response
/// `exp(-pi f t / q) * (a cos(wd t) + c sin(wd t))` for mid (`m`) and side (`s`).
#[derive(Clone, Copy)]
pub struct Mode {
    pub f: f32,
    pub q: f32,
    pub m: [f32; 2],
    pub s: [f32; 2],
}

pub struct BodyTable {
    pub modes: &'static [Mode],
    /// Direct (massless) path gains for mid and side.
    pub direct: [f32; 2],
}

include!("body_modes.rs");

pub fn body_table(kind: InstrumentKind, section: bool) -> &'static BodyTable {
    match (kind, section) {
        (InstrumentKind::Violin, false) => &SOLO_VIOLIN,
        (InstrumentKind::Viola, false) => &SOLO_VIOLA,
        (InstrumentKind::Cello, false) => &SOLO_CELLO,
        (InstrumentKind::Bass, false) => &SOLO_BASS,
        (InstrumentKind::Violin, true) => &SEC_VIOLIN,
        (InstrumentKind::Viola, true) => &SEC_VIOLA,
        (InstrumentKind::Cello, true) => &SEC_CELLO,
        (InstrumentKind::Bass, true) => &SEC_BASS,
    }
}

/// Changes to the wooden box itself (wear): all neutral by default.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BodyWear {
    /// Open seams and a wandering sound post: modes drift and lose Q, 0..1.
    pub seams: f64,
    /// Something loose (seam, fingerboard, fine tuner) buzzes against the plate, 0..1.
    pub buzz: f64,
    pub seed: u64,
}

impl Default for BodyWear {
    fn default() -> Self {
        Self { seams: 0.0, buzz: 0.0, seed: 1 }
    }
}

pub struct ViolinBody {
    fs: f64,
    kind: InstrumentKind,
    table: &'static BodyTable,
    size: f64,
    n: usize,
    a1: [f64; MAX_MODES],
    a2: [f64; MAX_MODES],
    cm: [[f64; 2]; MAX_MODES],
    cs: [[f64; 2]; MAX_MODES],
    /// Per-mode 1st-order spherical harmonic radiation weights (monopole W, front X, lateral Y, up Z)
    /// plus Weinreich (1997) frequency-dependent quadrupole lobe coefficients for dynamic 3D
    /// body-directivity sway projected onto the close-mic axis (applied input-side per CHIMERAX #3).
    rad_w: [f64; MAX_MODES],
    rad_x: [f64; MAX_MODES],
    rad_y: [f64; MAX_MODES],
    rad_z: [f64; MAX_MODES],
    rad_q: [f64; MAX_MODES],
    q_cos_a: [f64; MAX_MODES],
    q_sin_a: [f64; MAX_MODES],
    q_cross: [f64; MAX_MODES],
    dir_gain: [f64; MAX_MODES],
    dir_target: [f64; MAX_MODES],
    dir_slew: f64,
    w1: [f64; MAX_MODES],
    w2: [f64; MAX_MODES],
    direct: [f64; 2],
    // Bridge mute and low-mid fullness
    mute_shelf: [Biquad; 2],
    mute_peak: [Biquad; 2],
    full: [Biquad; 2],
    mute_gain: f64,
    last: (f64, f64),
    buzz: f64,
    buzz_lp: OnePole,
    buzz_state: f64,
}

impl ViolinBody {
    pub fn new(fs: f64, kind: InstrumentKind, body_size_scale: f64) -> Self {
        Self::with_table(fs, kind, body_table(kind, false), body_size_scale)
    }

    pub fn with_table(fs: f64, kind: InstrumentKind, table: &'static BodyTable, body_size_scale: f64) -> Self {
        let mut buzz_lp = OnePole::new();
        buzz_lp.set_cutoff(fs, 2500.0);
        let mut b = Self {
            fs,
            kind,
            table,
            size: body_size_scale,
            n: table.modes.len().min(MAX_MODES),
            a1: [0.0; MAX_MODES],
            a2: [0.0; MAX_MODES],
            cm: [[0.0; 2]; MAX_MODES],
            cs: [[0.0; 2]; MAX_MODES],
            rad_w: [1.0; MAX_MODES],
            rad_x: [0.0; MAX_MODES],
            rad_y: [0.0; MAX_MODES],
            rad_z: [0.0; MAX_MODES],
            rad_q: [0.0; MAX_MODES],
            q_cos_a: [0.0; MAX_MODES],
            q_sin_a: [0.0; MAX_MODES],
            q_cross: [0.0; MAX_MODES],
            dir_gain: [1.0; MAX_MODES],
            dir_target: [1.0; MAX_MODES],
            dir_slew: 1.0 - (-1.0 / (0.018 * fs.max(8_000.0))).exp(),
            w1: [0.0; MAX_MODES],
            w2: [0.0; MAX_MODES],
            direct: [table.direct[0] as f64, table.direct[1] as f64],
            mute_shelf: [Biquad::bypass(); 2],
            mute_peak: [Biquad::bypass(); 2],
            full: [Biquad::bypass(); 2],
            mute_gain: 1.0,
            last: (-1.0, -1.0),
            buzz: 0.0,
            buzz_lp,
            buzz_state: 0.0,
        };
        b.set_wear(BodyWear::default());
        b.update_controls(0.5, 0.5, 0.0);
        b
    }

    /// (Re)build the mode filters. A smaller `size` raises every mode.
    pub fn set_wear(&mut self, w: BodyWear) {
        let t = 1.0 / self.fs;
        let mut z = w.seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1;
        let mut rnd = || {
            z ^= z << 13;
            z ^= z >> 7;
            z ^= z << 17;
            (z >> 11) as f64 / (1u64 << 52) as f64 - 1.0
        };
        for (i, md) in self.table.modes.iter().take(self.n).enumerate() {
            let (dev_f, dev_q) = (rnd(), rnd());
            let f = (md.f as f64 / self.size * (1.0 + 0.06 * w.seams * dev_f)).clamp(20.0, 0.45 * self.fs);
            let q = (md.q as f64 * (1.0 - 0.6 * w.seams * dev_q.abs())).max(1.5);
            let alpha = std::f64::consts::PI * f / q;
            let wd = (TWO_PI * f).powi(2) - alpha * alpha;
            let wd = wd.max(1.0).sqrt();
            let r = (-alpha * t).exp();
            let (c, s) = ((wd * t).cos(), (wd * t).sin());
            self.a1[i] = -2.0 * r * c;
            self.a2[i] = r * r;
            for (dst, src) in [(&mut self.cm[i], md.m), (&mut self.cs[i], md.s)] {
                // tables are scaled for 48 kHz
                let k = 48_000.0 * t;
                let (a, cc) = (src[0] as f64 * k, src[1] as f64 * k);
                dst[0] = a;
                dst[1] = r * (-a * c + cc * s);
            }
            // Frequency-dependent 3D multipole directivity (normalized by body size):
            // A0 (~280 Hz violin) is omnidirectional (W); B1-/B1+ (~450-1400 Hz) radiates
            // front-back dipole (X) + lateral f-hole (Y); >500 Hz exhibits Weinreich (1997)
            // directional tone-color multipole lobes whose spatial frequency grows with ka ~ f.
            let f_norm = f / self.kind.body_scale().max(0.2);
            let omni = 1.0 / (1.0 + (f_norm / 540.0).powi(2));
            let beam = 1.0 - omni;
            let hi_beam = 1.0 - 1.0 / (1.0 + (f_norm / 1100.0).powi(2));
            // Deterministic per-mode 3D lobe orientations via golden-angle hash on mode index:
            // neighboring modes have orthogonal/opposite lobes so coarse mel-band energy stays
            // balanced while individual harmonics H2..H10 breathe independently with player sway.
            let phi_i = (i as f64 + 1.0) * 2.399_963_229_728_653; // golden angle (rad)
            let psi_i = (i as f64 + 1.0) * 1.618_033_988_749_895 * std::f64::consts::PI;
            let sign_z = if i % 2 == 0 { 1.0 } else { -1.0 };
            let sign_y = if (md.s[0] + md.s[1]) >= 0.0 { 1.0 } else { -1.0 };
            self.rad_w[i] = 0.38 + 0.62 * omni;
            self.rad_x[i] = 0.25 + 0.70 * beam;
            self.rad_y[i] = (0.16 + 0.65 * beam) * sign_y * phi_i.cos();
            self.rad_z[i] = (0.14 + 0.60 * beam) * sign_z * (0.45 + 0.55 * psi_i.cos().abs());
            // Weinreich ka-scaled multipole lobe depth (calibrated for ~1.5-1.8 dB CV24 with low mel cost)
            self.rad_q[i] = 0.36 * beam + 0.22 * hi_beam;
            self.q_cos_a[i] = phi_i.cos();
            self.q_sin_a[i] = phi_i.sin();
            self.q_cross[i] = psi_i.sin();
            self.dir_gain[i] = 1.0;
            self.dir_target[i] = 1.0;
        }
        self.buzz = w.buzz;
    }

    /// Update the 3D violinist posture orientation `(yaw_rad, pitch_rad)` relative to the
    /// close-mic capsule axis (CHIMERAX #6 / Weinreich 1997 Directional Tone Color).
    ///
    /// Projects each mode's 3D multipole `(W, X, Y, Z)` + `ka`-scaled quadrupole lobe onto
    /// the rotated close-mic axis in dB-symmetric form, normalized to exact `1.0` at `(0.0, 0.0)`
    /// so static calibration is untouched. Targets are slewed per sample on the resonator
    /// **input** (`x_in * dir_gain[i]`) so ringing body modes never click and dry mono
    /// correlation stays `>= 0.995`.
    pub fn set_radiation_pose(&mut self, yaw_rad: f64, pitch_rad: f64) {
        let yaw = if yaw_rad.is_finite() { yaw_rad.clamp(-0.35, 0.35) } else { 0.0 };
        let pitch = if pitch_rad.is_finite() { pitch_rad.clamp(-0.35, 0.35) } else { 0.0 };
        if yaw == 0.0 && pitch == 0.0 {
            for i in 0..self.n {
                self.dir_target[i] = 1.0;
            }
            return;
        }
        let (sin_y, cos_y) = yaw.sin_cos();
        let (sin_p, cos_p) = pitch.sin_cos();
        let s2y = (2.5 * yaw).sin();
        let s2p = (2.5 * pitch).sin();
        let sc = (2.0 * (yaw - pitch)).sin();
        for i in 0..self.n {
            let base = (self.rad_w[i] + self.rad_x[i]).max(1e-4);
            let proj_delta = (self.rad_x[i] * (cos_p * cos_y - 1.0)
                + self.rad_y[i] * cos_p * sin_y
                + self.rad_z[i] * sin_p)
                / base;
            let q_mod = self.rad_q[i]
                * (self.q_cos_a[i] * s2y + self.q_sin_a[i] * s2p + self.q_cross[i] * sc);
            // Symmetric log-space directivity preserves geometric-mean spectral balance (resL1)
            // while giving realistic +-2..3 dB uncorrelated partial breathing per mode.
            let log_g = (proj_delta + q_mod).clamp(-0.36, 0.36);
            self.dir_target[i] = log_g.exp();
        }
    }

    /// `brightness` is kept for API compatibility (the string owns it now).
    pub fn update_controls(&mut self, _brightness: f64, fullness: f64, sordino: f64) {
        if (fullness - self.last.0).abs() < 1e-5 && (sordino - self.last.1).abs() < 1e-5 {
            return;
        }
        self.last = (fullness, sordino);
        let sc = self.kind.body_scale();
        let s = sordino.clamp(0.0, 1.0);
        // A mute is mass on the bridge: the bridge hill drops in frequency and
        // everything above it is shielded from the body.
        let shelf = Biquad::high_shelf(self.fs, (1700.0 * sc.powf(0.6)).clamp(500.0, 2500.0) * (1.0 - 0.3 * s), 0.8, -15.0 * s);
        let peak = Biquad::peaking(self.fs, (1050.0 * sc.powf(0.6)).clamp(300.0, 1400.0) * (1.0 - 0.2 * s), 1.4, 5.0 * s.sqrt() * s.min(0.5) * 2.0);
        let full = Biquad::peaking(self.fs, (420.0 * sc).clamp(75.0, 500.0), 1.0, (fullness.clamp(0.0, 1.0) - 0.5) * 12.0);
        for ch in 0..2 {
            self.mute_shelf[ch].set_coeffs_from(shelf);
            self.mute_peak[ch].set_coeffs_from(peak);
            self.full[ch].set_coeffs_from(full);
        }
        self.mute_gain = 1.0 - 0.2 * s;
    }

    /// Bridge force in, (mid, side) sound pressure out.
    ///
    /// CHIMERAX #3 ("Preserving the Ringing Body"): dynamic gain (`mute_gain`) is applied
    /// on the **input** (`x_in = x * g`) of every modal resonator rather than scaling the
    /// output (`m * g`), so already-ringing modal tails decay smoothly with zero step-clicks
    /// whenever `sordino` or dynamic mode scaling changes mid-note.
    #[inline]
    pub fn process_ms(&mut self, x: f64) -> (f64, f64) {
        let x_in = x * self.mute_gain;
        let (mut m, mut s) = (self.direct[0] * x_in, self.direct[1] * x_in);
        let slew = self.dir_slew;
        for i in 0..self.n {
            let dg = self.dir_gain[i] + slew * (self.dir_target[i] - self.dir_gain[i]);
            self.dir_gain[i] = dg;
            let w = x_in * dg - self.a1[i] * self.w1[i] - self.a2[i] * self.w2[i];
            m += self.cm[i][0] * w + self.cm[i][1] * self.w1[i];
            s += self.cs[i][0] * w + self.cs[i][1] * self.w1[i];
            self.w2[i] = self.w1[i];
            self.w1[i] = w;
        }
        if self.buzz > 0.0 {
            // A loose part lifts off on one half of the plate motion and lands with a tick.
            let thr = 0.004 / (0.05 + self.buzz);
            let gap = (m - thr).max(0.0);
            let hit = self.buzz_lp.process(gap - self.buzz_state);
            self.buzz_state = gap;
            m += self.buzz * 2.5 * hit;
            s += self.buzz * 1.2 * hit;
        }
        let m = self.full[0].process(self.mute_peak[0].process(self.mute_shelf[0].process(m)));
        let s = self.full[1].process(self.mute_peak[1].process(self.mute_shelf[1].process(s)));
        (m, s)
    }

    #[inline]
    pub fn process_stereo(&mut self, bridge_force: f64) -> (f64, f64) {
        let (m, s) = self.process_ms(bridge_force);
        (m + s, m - s)
    }

    /// Bridge force in, 4-channel 1st-order spherical harmonic `[W, X, Y, Z]` acoustic
    /// radiation out (compatible with VRIL `Radiator4` / 3D Image-Source stages).
    #[inline]
    pub fn process_radiator4(&mut self, x: f64) -> [f64; 4] {
        let x_in = x * self.mute_gain;
        let mut rw = self.direct[0] * x_in * 0.85;
        let mut rx = self.direct[0] * x_in * 0.45;
        let mut ry = self.direct[1] * x_in;
        let mut rz = self.direct[0] * x_in * 0.25;
        for i in 0..self.n {
            let w = x_in - self.a1[i] * self.w1[i] - self.a2[i] * self.w2[i];
            let m_i = self.cm[i][0] * w + self.cm[i][1] * self.w1[i];
            let s_i = self.cs[i][0] * w + self.cs[i][1] * self.w1[i];
            rw += m_i * self.rad_w[i];
            rx += m_i * self.rad_x[i];
            ry += s_i;
            rz += m_i * self.rad_z[i];
            self.w2[i] = self.w1[i];
            self.w1[i] = w;
        }
        let rw = self.full[0].process(self.mute_peak[0].process(self.mute_shelf[0].process(rw)));
        let ry = self.full[1].process(self.mute_peak[1].process(self.mute_shelf[1].process(ry)));
        [rw, rx, ry, rz]
    }

    /// Exact discrete-time modal transfer magnitude `|H(f)|` of the body at `freq_hz`.
    pub fn transfer_mag_at(&self, freq_hz: f64) -> f64 {
        let w = TWO_PI * (freq_hz.clamp(20.0, 0.48 * self.fs)) / self.fs;
        let (s1, c1) = (-w).sin_cos();
        let (s2, c2) = (-2.0 * w).sin_cos();
        let (mut re_m, mut im_m) = (self.direct[0], 0.0);
        let (mut re_s, mut im_s) = (self.direct[1], 0.0);
        for i in 0..self.n {
            let dr = 1.0 + self.a1[i] * c1 + self.a2[i] * c2;
            let di = self.a1[i] * s1 + self.a2[i] * s2;
            let inv = 1.0 / (dr * dr + di * di).max(1e-12);
            let nm_r = self.cm[i][0] + self.cm[i][1] * c1;
            let nm_i = self.cm[i][1] * s1;
            re_m += (nm_r * dr + nm_i * di) * inv;
            im_m += (nm_i * dr - nm_r * di) * inv;
            let ns_r = self.cs[i][0] + self.cs[i][1] * c1;
            let ns_i = self.cs[i][1] * s1;
            re_s += (ns_r * dr + ns_i * di) * inv;
            im_s += (ns_i * dr - ns_r * di) * inv;
        }
        (re_m * re_m + im_m * im_m + 0.5 * (re_s * re_s + im_s * im_s)).sqrt()
    }

    /// Weighted harmonic RMS body transfer gain for a note at fundamental `f0_hz`
    /// (used for two-way passive bridge-admittance loading).
    pub fn modal_rms_gain(&self, f0_hz: f64) -> f64 {
        let mut num = 0.0;
        let mut den = 0.0;
        for h in 1..=6 {
            let fh = f0_hz * h as f64;
            if fh >= 0.45 * self.fs {
                break;
            }
            // Helmholtz bowed-string power falls ~1/h^2 across harmonics.
            let wt = 1.0 / ((h * h) as f64);
            let m = self.transfer_mag_at(fh);
            num += wt * m * m;
            den += wt;
        }
        if den <= 0.0 {
            1.0
        } else {
            (num / den).sqrt().max(1e-4)
        }
    }

    pub fn reset(&mut self) {
        self.w1 = [0.0; MAX_MODES];
        self.w2 = [0.0; MAX_MODES];
        self.dir_gain = [1.0; MAX_MODES];
        self.dir_target = [1.0; MAX_MODES];
        for ch in 0..2 {
            self.mute_shelf[ch].reset();
            self.mute_peak[ch].reset();
            self.full[ch].reset();
        }
        self.buzz_state = 0.0;
    }
}

/// The four open strings, driven through the bridge by whatever is being played.
pub struct SympatheticStrings {
    delays: [DelayLine; 4],
    lps: [OnePole; 4],
    d_samples: [f64; 4],
    gain: [f64; 4],
    /// Strings damped by the left hand or being bowed themselves (0 = free, 1 = damped).
    pub damp: [f64; 4],
}

impl SympatheticStrings {
    pub fn new(fs: f64, kind: InstrumentKind) -> Self {
        let open = kind.open_midi();
        let max_len = (fs / 26.0) as usize + 16;
        let mut s = Self {
            delays: std::array::from_fn(|_| DelayLine::new(max_len)),
            lps: [OnePole::new(); 4],
            d_samples: [0.0; 4],
            gain: [0.0; 4],
            damp: [0.0; 4],
        };
        s.tune(fs, open, [0.0; 4]);
        s
    }

    /// Retune (slipped pegs detune the sympathetic strings too).
    pub fn tune(&mut self, fs: f64, open_midi: [f64; 4], cents: [f64; 4]) {
        for i in 0..4 {
            let hz = midi_to_hz(open_midi[i] + cents[i] / 100.0);
            self.lps[i].set_cutoff(fs, (hz * 18.0).min(0.4 * fs));
            self.d_samples[i] = (fs / hz - self.lps[i].phase_delay(fs, hz)).max(2.0);
            // free decay of an open string: about 3 sqrt(f) dB per second
            self.gain[i] = 10f64.powf(-3.0 * hz.sqrt() / hz / 20.0);
        }
    }

    #[inline]
    pub fn process(&mut self, bridge_in: f64) -> f64 {
        let mut sum = 0.0;
        for i in 0..4 {
            let g = self.gain[i] * (1.0 - 0.5 * self.damp[i]);
            let y = self.lps[i].process(self.delays[i].read_cubic(self.d_samples[i])) * g;
            self.delays[i].write(y + bridge_in);
            sum += y;
        }
        sum
    }

    pub fn reset(&mut self) {
        for d in &mut self.delays {
            d.clear();
        }
        for lp in &mut self.lps {
            lp.reset();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn body_96_modes_physical_sanity_and_transfer() {
        assert_eq!(MAX_MODES, 96);
        assert_eq!(SOLO_VIOLIN.modes.len(), 96);

        let mut b = ViolinBody::new(48_000.0, InstrumentKind::Violin, 1.0);
        for md in SOLO_VIOLIN.modes {
            assert!(md.f >= 265.0 && md.f <= 10_550.0, "mode freq out of range: {}", md.f);
            assert!(md.q >= 10.0 && md.q <= 55.0, "mode Q out of range: {}", md.q);
            assert!(md.m[0].is_finite() && md.m[1].is_finite() && md.s[0].is_finite() && md.s[1].is_finite());
        }

        // Verify A0 (~275 Hz), B1- (~460 Hz), B1+ (~530 Hz), no 1600 Hz hole, and bridge hill (2.1-2.8 kHz)
        let db = |f: f64| 20.0 * b.transfer_mag_at(f).max(1e-12).log10();
        let db_160 = db(160.0);
        let db_285 = db(285.0);
        let db_460 = db(460.0);
        let db_530 = db(530.0);
        let db_1600 = db(1600.0);
        let db_2500 = db(2500.0);
        assert!(db_285 > db_160 + 8.0, "A0 (~275-285 Hz) must rise cleanly above sub-A0 rolloff: {db_285:.2} vs {db_160:.2}");
        assert!(db_460 - db_530 < 6.0 && db_530 - db_460 < 6.0, "B1-/B1+ balanced: {db_460:.2} vs {db_530:.2}");
        assert!(db_1600 > db_530 - 6.0, "No deep 1600 Hz hole: {db_1600:.2} vs {db_530:.2}");
        assert!(db_2500 > db_1600, "Bridge hill (~2.5 kHz) rises above midrange: {db_2500:.2} vs {db_1600:.2}");

        // Real-time impulse stability & decay check on both process_ms and process_radiator4
        let mut early_sq = 0.0;
        let mut late_sq = 0.0;
        for i in 0..4800 {
            let x = if i == 0 { 1.0 } else { 0.0 };
            let (m, s) = b.process_ms(x);
            assert!(m.is_finite() && s.is_finite());
            if (16..1024).contains(&i) {
                early_sq += m * m;
            } else if i >= 2400 {
                late_sq += m * m;
            }
        }
        assert!(early_sq > 1e-6 && late_sq < early_sq * 0.1, "body ring failed to decay: early={early_sq}, late={late_sq}");

        b.reset();
        let rad = b.process_radiator4(1.0);
        assert!(rad.iter().all(|v| v.is_finite()));
    }

    #[test]
    fn input_side_modal_gain_preserves_ringing_body_without_step_click() {
        let mut b = ViolinBody::new(48_000.0, InstrumentKind::Violin, 1.0);
        // Excite body into strong resonance, then step mute_gain while ringing freely (x = 0).
        let mut prev = 0.0_f64;
        for i in 0..240 {
            let x = if i < 64 { (TWO_PI * 440.0 * i as f64 / 48_000.0).sin() * 0.25 } else { 0.0 };
            let (m, _) = b.process_ms(x);
            prev = m;
        }
        // Step mute_gain sharply from 1.0 -> 0.5 while body is ringing freely (x == 0).
        // With input-side gain placement, the ringing modal states must continue seamlessly
        // without any output-side step jump (|m_step - m_cont| == 0.0 for x == 0).
        let mut b_ref = ViolinBody::new(48_000.0, InstrumentKind::Violin, 1.0);
        for i in 0..240 {
            let x = if i < 64 { (TWO_PI * 440.0 * i as f64 / 48_000.0).sin() * 0.25 } else { 0.0 };
            let _ = b_ref.process_ms(x);
        }
        b.mute_gain = 0.5;
        let (m_step, s_step) = b.process_ms(0.0);
        let (m_ref, s_ref) = b_ref.process_ms(0.0);
        assert!(prev.abs() > 1e-4, "body must be actively ringing before step");
        assert!(
            (m_step - m_ref).abs() < 1e-12 && (s_step - s_ref).abs() < 1e-12,
            "input-side modal gain must not click ringing body when x=0: diff_m={}, diff_s={}",
            (m_step - m_ref).abs(),
            (s_step - s_ref).abs()
        );
    }

    #[test]
    fn dynamic_3d_multipole_pose_is_unity_at_rest_and_modulates_modes_uncorrelatedly() {
        let mut b = ViolinBody::new(48_000.0, InstrumentKind::Violin, 1.0);
        b.set_radiation_pose(0.0, 0.0);
        assert!(b.dir_target[..b.n].iter().all(|&g| (g - 1.0).abs() < 1e-12));

        b.set_radiation_pose(0.18, -0.14);
        let hi_gains = &b.dir_target[16..b.n];
        let min_g = hi_gains.iter().copied().fold(f64::INFINITY, f64::min);
        let max_g = hi_gains.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let geo_mean = (hi_gains.iter().map(|g| g.ln()).sum::<f64>() / hi_gains.len() as f64).exp();
        assert!(min_g < 0.90 && max_g > 1.10, "3D sway must modulate upper modes both up and down: [{min_g:.3}, {max_g:.3}]");
        assert!((geo_mean - 1.0).abs() < 0.12, "geometric mean gain must stay balanced near 1.0: {geo_mean:.3}");
    }
}
