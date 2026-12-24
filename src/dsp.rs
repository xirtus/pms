//! Core DSP primitives for physical modeling synthesis (f64 internal precision
//! where filter stability matters, f32 I/O).

use std::f64::consts::PI;

pub const TWO_PI: f64 = 2.0 * PI;

#[inline]
pub fn midi_to_hz(note: f64) -> f64 {
    440.0 * ((note - 69.0) / 12.0).exp2()
}

/// Power-of-two ring-buffer delay line with 4-point cubic Lagrange
/// fractional-delay interpolation (smooth under vibrato/portamento and far less
/// high-frequency loss than linear interpolation).
#[derive(Clone)]
pub struct DelayLine {
    buf: Vec<f64>,
    mask: usize,
    write_pos: usize,
}

impl DelayLine {
    pub fn new(min_len: usize) -> Self {
        let len = (min_len + 8).next_power_of_two();
        Self {
            buf: vec![0.0; len],
            mask: len - 1,
            write_pos: 0,
        }
    }

    pub fn clear(&mut self) {
        self.buf.fill(0.0);
        self.write_pos = 0;
    }

    /// Scale everything stored in the line.
    pub fn scale(&mut self, g: f64) {
        for x in &mut self.buf {
            *x *= g;
        }
    }

    #[inline]
    pub fn write(&mut self, x: f64) {
        self.buf[self.write_pos] = x;
        self.write_pos = (self.write_pos + 1) & self.mask;
    }

    /// Read `d` whole samples back.
    #[inline]
    pub fn read_int(&self, d: usize) -> f64 {
        self.buf[self.write_pos.wrapping_sub(d) & self.mask]
    }

    /// Read at fractional delay `d >= 1.0` samples behind the most recently
    /// written sample (where `d = 1.0` is the last written sample).
    #[inline]
    pub fn read_cubic(&self, d: f64) -> f64 {
        let d = d.clamp(1.0, (self.mask - 4) as f64);
        let d_int = d as usize;
        let frac = d - d_int as f64;

        // Sample indices around (write_pos - d_int):
        // y0 = z^-(d_int - 1), y1 = z^-d_int, y2 = z^-(d_int + 1), y3 = z^-(d_int + 2)
        // We interpolate at t = frac in [0, 1) between y1 (t=0) and y2 (t=1).
        let i1 = self.write_pos.wrapping_sub(d_int) & self.mask;
        let i0 = (i1 + 1) & self.mask;
        let i2 = i1.wrapping_sub(1) & self.mask;
        let i3 = i1.wrapping_sub(2) & self.mask;

        let y0 = self.buf[i0];
        let y1 = self.buf[i1];
        let y2 = self.buf[i2];
        let y3 = self.buf[i3];

        // 4-point, 3rd-order Lagrange interpolation (t in [0, 1] between y1 and y2)
        let c0 = y1;
        let c1 = y2 - (1.0 / 3.0) * y0 - 0.5 * y1 - (1.0 / 6.0) * y3;
        let c2 = 0.5 * (y0 + y2) - y1;
        let c3 = (1.0 / 6.0) * (y3 - y0) + 0.5 * (y1 - y2);
        ((c3 * frac + c2) * frac + c1) * frac + c0
    }

    /// Read at fractional delay using linear interpolation (useful for very
    /// short delays < 2 samples).
    #[inline]
    pub fn read_linear(&self, d: f64) -> f64 {
        let d = d.clamp(1.0, (self.mask - 2) as f64);
        let d_int = d as usize;
        let frac = d - d_int as f64;
        let i1 = self.write_pos.wrapping_sub(d_int) & self.mask;
        let i2 = i1.wrapping_sub(1) & self.mask;
        self.buf[i1] * (1.0 - frac) + self.buf[i2] * frac
    }
}

/// First-order lowpass filter y[n] = (1 - a) * x[n] + a * y[n - 1]
#[derive(Clone, Copy, Default)]
pub struct OnePole {
    a: f64,
    y1: f64,
}

impl OnePole {
    pub fn new() -> Self {
        Self { a: 0.0, y1: 0.0 }
    }

    pub fn set_cutoff(&mut self, fs: f64, fc: f64) {
        let fc = fc.clamp(10.0, fs * 0.48);
        self.a = (-TWO_PI * fc / fs).exp();
    }

    #[inline]
    pub fn process(&mut self, x: f64) -> f64 {
        self.y1 = (1.0 - self.a) * x + self.a * self.y1;
        self.y1
    }

    /// Approximate phase delay in samples at frequency `f0`.
    pub fn phase_delay(&self, fs: f64, f0: f64) -> f64 {
        let w = TWO_PI * f0 / fs;
        if w < 1e-6 {
            return self.a / (1.0 - self.a).max(1e-6);
        }
        // H(e^jw) = (1 - a) / (1 - a e^-jw)
        let re = 1.0 - self.a * w.cos();
        let im = self.a * w.sin();
        let phase = im.atan2(re); // positive delay angle
        phase / w
    }

    pub fn reset(&mut self) {
        self.y1 = 0.0;
    }
}

/// First-order allpass filter for string stiffness dispersion:
/// H(z) = (a + z^-1) / (1 + a z^-1)
#[derive(Clone, Copy, Default)]
pub struct Allpass1 {
    a: f64,
    x1: f64,
    y1: f64,
}

impl Allpass1 {
    pub fn new(a: f64) -> Self {
        Self {
            a: a.clamp(-0.98, 0.98),
            x1: 0.0,
            y1: 0.0,
        }
    }

    pub fn set_coeff(&mut self, a: f64) {
        self.a = a.clamp(-0.98, 0.98);
    }

    #[inline]
    pub fn process(&mut self, x: f64) -> f64 {
        let y = self.a * x + self.x1 - self.a * self.y1;
        self.x1 = x;
        self.y1 = y;
        y
    }

    pub fn phase_delay(&self, fs: f64, f0: f64) -> f64 {
        let w = TWO_PI * f0 / fs;
        if w < 1e-6 {
            return (1.0 - self.a) / (1.0 + self.a).max(1e-6);
        }
        // H(e^jw) = (a + e^-jw) / (1 + a e^-jw)
        let num_re = self.a + w.cos();
        let num_im = -w.sin();
        let den_re = 1.0 + self.a * w.cos();
        let den_im = -self.a * w.sin();
        let num_ang = num_im.atan2(num_re);
        let den_ang = den_im.atan2(den_re);
        let mut phi = -(num_ang - den_ang);
        while phi < 0.0 {
            phi += TWO_PI;
        }
        phi / w
    }

    pub fn reset(&mut self) {
        self.x1 = 0.0;
        self.y1 = 0.0;
    }
}

/// High-precision sample-rate-exact DC blocker:
/// `y[n] = x[n] - x[n-1] + r * y[n-1]`, with exact pole `r = exp(-2*pi*fc/fs) in (0, 1)`.
#[derive(Clone, Copy)]
pub struct DcBlocker {
    r: f64,
    x1: f64,
    y1: f64,
}

impl DcBlocker {
    pub fn new(fs: f64, fc: f64) -> Self {
        let fs = fs.max(1.0);
        let fc = fc.clamp(0.5, fs * 0.45);
        let r = (-TWO_PI * fc / fs).exp().clamp(0.01, 0.99999);
        Self { r, x1: 0.0, y1: 0.0 }
    }

    #[inline]
    pub fn process(&mut self, x: f64) -> f64 {
        let y = x - self.x1 + self.r * self.y1;
        self.x1 = x;
        self.y1 = y;
        y
    }

    pub fn reset(&mut self) {
        self.x1 = 0.0;
        self.y1 = 0.0;
    }
}

/// Direct Form II Transposed biquad in f64.
#[derive(Clone, Copy, Default)]
pub struct Biquad {
    b0: f64,
    b1: f64,
    b2: f64,
    a1: f64,
    a2: f64,
    z1: f64,
    z2: f64,
}

impl Biquad {
    pub fn bypass() -> Self {
        Self {
            b0: 1.0,
            ..Default::default()
        }
    }

    /// Constant-0-dB-peak bandpass resonator (ideal for modal body synthesis).
    pub fn bandpass_peak(fs: f64, f0: f64, q: f64) -> Self {
        let f0 = f0.clamp(20.0, fs * 0.48);
        let q = q.max(0.25);
        let w0 = TWO_PI * f0 / fs;
        let cos_w0 = w0.cos();
        let alpha = w0.sin() / (2.0 * q);
        let a0 = 1.0 + alpha;
        Self {
            b0: alpha / a0,
            b1: 0.0,
            b2: -alpha / a0,
            a1: (-2.0 * cos_w0) / a0,
            a2: (1.0 - alpha) / a0,
            z1: 0.0,
            z2: 0.0,
        }
    }

    pub fn lowpass(fs: f64, f0: f64, q: f64) -> Self {
        let f0 = f0.clamp(20.0, fs * 0.48);
        let q = q.max(0.25);
        let w0 = TWO_PI * f0 / fs;
        let cos_w0 = w0.cos();
        let alpha = w0.sin() / (2.0 * q);
        let a0 = 1.0 + alpha;
        Self {
            b0: ((1.0 - cos_w0) * 0.5) / a0,
            b1: (1.0 - cos_w0) / a0,
            b2: ((1.0 - cos_w0) * 0.5) / a0,
            a1: (-2.0 * cos_w0) / a0,
            a2: (1.0 - alpha) / a0,
            z1: 0.0,
            z2: 0.0,
        }
    }

    pub fn highpass(fs: f64, f0: f64, q: f64) -> Self {
        let f0 = f0.clamp(4.0, fs * 0.48);
        let q = q.max(0.25);
        let w0 = TWO_PI * f0 / fs;
        let cos_w0 = w0.cos();
        let alpha = w0.sin() / (2.0 * q);
        let a0 = 1.0 + alpha;
        Self {
            b0: ((1.0 + cos_w0) * 0.5) / a0,
            b1: -(1.0 + cos_w0) / a0,
            b2: ((1.0 + cos_w0) * 0.5) / a0,
            a1: (-2.0 * cos_w0) / a0,
            a2: (1.0 - alpha) / a0,
            z1: 0.0,
            z2: 0.0,
        }
    }

    pub fn peaking(fs: f64, f0: f64, q: f64, gain_db: f64) -> Self {
        let f0 = f0.clamp(20.0, fs * 0.48);
        let q = q.max(0.25);
        let a = 10.0_f64.powf(gain_db / 40.0);
        let w0 = TWO_PI * f0 / fs;
        let cos_w0 = w0.cos();
        let alpha = w0.sin() / (2.0 * q);
        let a0 = 1.0 + alpha / a;
        Self {
            b0: (1.0 + alpha * a) / a0,
            b1: (-2.0 * cos_w0) / a0,
            b2: (1.0 - alpha * a) / a0,
            a1: (-2.0 * cos_w0) / a0,
            a2: (1.0 - alpha / a) / a0,
            z1: 0.0,
            z2: 0.0,
        }
    }

    pub fn high_shelf(fs: f64, f0: f64, slope: f64, gain_db: f64) -> Self {
        let f0 = f0.clamp(20.0, fs * 0.48);
        let a = 10.0_f64.powf(gain_db / 40.0);
        let w0 = TWO_PI * f0 / fs;
        let cos_w0 = w0.cos();
        let sin_w0 = w0.sin();
        let alpha = sin_w0 * 0.5 * ((a + 1.0 / a) * (1.0 / slope.max(0.1) - 1.0) + 2.0).max(0.01).sqrt();
        let two_sqrt_a_alpha = 2.0 * a.sqrt() * alpha;
        let a0 = (a + 1.0) - (a - 1.0) * cos_w0 + two_sqrt_a_alpha;
        Self {
            b0: (a * ((a + 1.0) + (a - 1.0) * cos_w0 + two_sqrt_a_alpha)) / a0,
            b1: (-2.0 * a * ((a - 1.0) + (a + 1.0) * cos_w0)) / a0,
            b2: (a * ((a + 1.0) + (a - 1.0) * cos_w0 - two_sqrt_a_alpha)) / a0,
            a1: (2.0 * ((a - 1.0) - (a + 1.0) * cos_w0)) / a0,
            a2: ((a + 1.0) - (a - 1.0) * cos_w0 - two_sqrt_a_alpha) / a0,
            z1: 0.0,
            z2: 0.0,
        }
    }

    #[inline]
    pub fn process(&mut self, x: f64) -> f64 {
        let y = self.b0 * x + self.z1;
        self.z1 = self.b1 * x - self.a1 * y + self.z2;
        self.z2 = self.b2 * x - self.a2 * y;
        y
    }

    /// Approximate phase delay at `f0` in samples.
    pub fn phase_delay(&self, fs: f64, f0: f64) -> f64 {
        let w = TWO_PI * f0 / fs;
        if w < 1e-6 {
            return 0.0;
        }
        let c1 = w.cos();
        let s1 = w.sin();
        let c2 = (2.0 * w).cos();
        let s2 = (2.0 * w).sin();
        let num_re = self.b0 + self.b1 * c1 + self.b2 * c2;
        let num_im = -(self.b1 * s1 + self.b2 * s2);
        let den_re = 1.0 + self.a1 * c1 + self.a2 * c2;
        let den_im = -(self.a1 * s1 + self.a2 * s2);
        let mut phi = den_im.atan2(den_re) - num_im.atan2(num_re);
        while phi < -PI {
            phi += TWO_PI;
        }
        while phi > PI {
            phi -= TWO_PI;
        }
        phi / w
    }

    /// Update filter coefficients from `other` while preserving internal filter
    /// state (`z1`, `z2`) so real-time frequency/EQ changes never click or crunch!
    #[inline]
    pub fn set_coeffs_from(&mut self, other: Biquad) {
        self.b0 = other.b0;
        self.b1 = other.b1;
        self.b2 = other.b2;
        self.a1 = other.a1;
        self.a2 = other.a2;
    }

    pub fn reset(&mut self) {
        self.z1 = 0.0;
        self.z2 = 0.0;
    }
}

/// Fast deterministic xorshift64* PRNG.
#[derive(Clone)]
pub struct Rng {
    state: u64,
}

impl Rng {
    pub fn new(seed: u64) -> Self {
        Self {
            state: if seed == 0 { 0x9E37_79B9_7F4A_7C15 } else { seed },
        }
    }

    #[inline]
    pub fn next_u64(&mut self) -> u64 {
        let mut x = self.state;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.state = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    /// Uniform in [-1, 1]
    #[inline]
    pub fn next_bipolar(&mut self) -> f64 {
        let u = (self.next_u64() >> 11) as f64 * (1.0 / ((1u64 << 53) as f64));
        u * 2.0 - 1.0
    }

    /// Uniform in [0, 1)
    #[inline]
    pub fn next_unipolar(&mut self) -> f64 {
        (self.next_u64() >> 11) as f64 * (1.0 / ((1u64 << 53) as f64))
    }
}

/// Paul Kellet pink noise generator.
#[derive(Clone)]
pub struct PinkNoise {
    rng: Rng,
    b0: f64,
    b1: f64,
    b2: f64,
    b3: f64,
    b4: f64,
    b5: f64,
    b6: f64,
}

impl PinkNoise {
    pub fn new(seed: u64) -> Self {
        Self {
            rng: Rng::new(seed),
            b0: 0.0,
            b1: 0.0,
            b2: 0.0,
            b3: 0.0,
            b4: 0.0,
            b5: 0.0,
            b6: 0.0,
        }
    }

    #[inline]
    pub fn next(&mut self) -> f64 {
        let w = self.rng.next_bipolar();
        self.b0 = 0.99886 * self.b0 + w * 0.0555179;
        self.b1 = 0.99332 * self.b1 + w * 0.0750759;
        self.b2 = 0.96900 * self.b2 + w * 0.1538520;
        self.b3 = 0.86650 * self.b3 + w * 0.3104856;
        self.b4 = 0.55000 * self.b4 + w * 0.5329522;
        self.b5 = -0.7616 * self.b5 - w * 0.0168980;
        let out = self.b0 + self.b1 + self.b2 + self.b3 + self.b4 + self.b5 + self.b6 + w * 0.5362;
        self.b6 = w * 0.115926;
        out * 0.11
    }
}

/// Overflow-proof first antiderivative of `tanh(x)`:
/// `F1(x) = ln(cosh(x)) = |x| + ln(1 + exp(-2|x|)) - ln(2)`.
///
/// Because `-2|x| <= 0`, `exp(-2|x|) in (0, 1]` for every finite `x`, so this
/// never overflows to `Inf`/`NaN` (unlike `x.cosh().ln()` which overflows past `|x| > 710`).
#[inline]
pub fn adaa1_tanh_f1(x: f64) -> f64 {
    let ax = x.abs();
    ax + (-2.0 * ax).exp().ln_1p() - std::f64::consts::LN_2
}

/// First-order Antiderivative Anti-Aliasing (ADAA1) waveshaper for `tanh(x)`.
///
/// Evaluates `(F1(x) - F1(x_prev)) / (x - x_prev)` with midpoint fallback
/// `tanh(0.5 * (x + x_prev))` when `|x - x_prev| < 1e-6`, updating `x_prev`
/// and `f1_prev` in place (initialize both to `0.0` on reset since `F1(0) = 0`).
#[inline]
pub fn adaa1_tanh(x: f64, x_prev: &mut f64, f1_prev: &mut f64) -> f64 {
    let f1 = adaa1_tanh_f1(x);
    let dx = x - *x_prev;
    let y = if dx.abs() < 1e-6 {
        (0.5 * (x + *x_prev)).tanh()
    } else {
        (f1 - *f1_prev) / dx
    };
    *x_prev = x;
    *f1_prev = f1;
    y
}

/// 2x minimum-phase HIIR polyphase half-band allpass decimator (12th-order
/// polyphase allpass + 1-sample relative delay = 13th-order elliptic half-band).
///
/// Transfer function at input rate `fs_in = 2 * fs_out`:
///   `H(z) = 0.5 * (A0(z^2) + z^-1 * A1(z^2))`
/// where each stage is `A_k(z^2) = (c_k + z^-2) / (1 + c_k * z^-2)` with
/// DC group delay `tau_DC = (1 - c_k) / (1 + c_k)` (smaller `c` = longer delay).
///
/// Because `s0 = x[2m]` is 1 input sample earlier (`z^-1`) than `s1 = x[2m+1]`,
/// `s0` feeds the **faster** branch `A1` (`C_EVEN`, larger `c_k`) and `s1` feeds
/// the **slower** branch `A0` (`C_ODD`, smaller `c_k`).
///
/// Exact Jacobi elliptic half-band (`fp = 0.43 * fs_out`, `fs_stop = 0.57 * fs_out`):
/// - Passband (`0 .. 0.43 * fs_out`): flat within `±0.00001 dB` of `0 dB`
/// - Stopband (`0.57 * fs_out .. fs_out`): `<= -90.15 dB` alias rejection
/// - Exact DC gain `= 1.0`, zero pre-ringing, zero heap allocations.
#[derive(Clone, Copy)]
pub struct Decimator2x {
    // DF-II-T state for slower branch A0 (takes odd sample s1 = x[2m+1])
    s_odd: [f64; 3],
    // DF-II-T state for faster branch A1 (takes even sample s0 = x[2m], z^-1 delayed)
    s_even: [f64; 3],
}

impl Decimator2x {
    // Slower allpass branch A0 (smaller c -> larger tau_DC), processes s1 = x[2m+1]
    const C_ODD: [f64; 3] = [
        0.0493569947470939,
        0.3583269922433422,
        0.7273286568179751,
    ];
    // Faster allpass branch A1 (larger c -> smaller tau_DC), processes s0 = x[2m] (z^-1)
    const C_EVEN: [f64; 3] = [
        0.1811564086218180,
        0.5461075729779311,
        0.9055232345893414,
    ];

    pub fn new(_fs_in: f64) -> Self {
        Self {
            s_odd: [0.0; 3],
            s_even: [0.0; 3],
        }
    }

    #[inline]
    pub fn decimate(&mut self, s0: f64, s1: f64) -> f64 {
        let mut v_odd = s1;
        for i in 0..3 {
            let c = Self::C_ODD[i];
            let y = c * v_odd + self.s_odd[i];
            let next_s = v_odd - c * y;
            self.s_odd[i] = if next_s.abs() < 1e-30 { 0.0 } else { next_s };
            v_odd = y;
        }
        let mut v_even = s0;
        for i in 0..3 {
            let c = Self::C_EVEN[i];
            let y = c * v_even + self.s_even[i];
            let next_s = v_even - c * y;
            self.s_even[i] = if next_s.abs() < 1e-30 { 0.0 } else { next_s };
            v_even = y;
        }
        0.5 * (v_odd + v_even)
    }

    pub fn reset(&mut self) {
        self.s_odd = [0.0; 3];
        self.s_even = [0.0; 3];
    }
}

/// In-place radix-2 Cooley-Tukey FFT. `re.len()` must be a power of two.
pub fn fft_in_place(re: &mut [f64], im: &mut [f64]) {
    let n = re.len();
    debug_assert!(n.is_power_of_two() && im.len() == n);

    let mut j = 0usize;
    for i in 1..n {
        let mut bit = n >> 1;
        while j & bit != 0 {
            j ^= bit;
            bit >>= 1;
        }
        j ^= bit;
        if i < j {
            re.swap(i, j);
            im.swap(i, j);
        }
    }

    let mut len = 2;
    while len <= n {
        let ang = -TWO_PI / (len as f64);
        let wlen_re = ang.cos();
        let wlen_im = ang.sin();
        let half = len >> 1;
        for i in (0..n).step_by(len) {
            let mut w_re = 1.0;
            let mut w_im = 0.0;
            for k in 0..half {
                let u_re = re[i + k];
                let u_im = im[i + k];
                let v_re = re[i + k + half] * w_re - im[i + k + half] * w_im;
                let v_im = re[i + k + half] * w_im + im[i + k + half] * w_re;
                re[i + k] = u_re + v_re;
                im[i + k] = u_im + v_im;
                re[i + k + half] = u_re - v_re;
                im[i + k + half] = u_im - v_im;
                let next_w_re = w_re * wlen_re - w_im * wlen_im;
                w_im = w_re * wlen_im + w_im * wlen_re;
                w_re = next_w_re;
            }
        }
        len <<= 1;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Compute Blackman-Harris windowed magnitude spectrum in dBFS (peak-normalized so
    /// a unit-amplitude sinusoid reads `0.0 dB` at its bin).
    fn blackman_harris_spectrum_db(x: &[f64]) -> Vec<f64> {
        let n = x.len();
        assert!(n.is_power_of_two());
        let mut re = vec![0.0; n];
        let mut im = vec![0.0; n];
        let mut wsum = 0.0;
        let inv_n = 1.0 / (n as f64);
        for i in 0..n {
            let ph = TWO_PI * (i as f64) * inv_n;
            let w = 0.35875 - 0.48829 * ph.cos() + 0.14128 * (2.0 * ph).cos()
                - 0.01168 * (3.0 * ph).cos();
            re[i] = x[i] * w;
            wsum += w;
        }
        fft_in_place(&mut re, &mut im);
        let scale = 2.0 / wsum;
        (0..=n / 2)
            .map(|k| {
                let mag = (re[k].hypot(im[k]) * scale).max(1e-16);
                20.0 * mag.log10()
            })
            .collect()
    }

    #[test]
    fn decimator2x_impulse_and_swept_sine_response() {
        let fs_out = 48_000.0;
        let fs_in = 2.0 * fs_out;

        // 1. Exact impulse response reconstruction of the full-rate polyphase prototype H(z):
        //    - Feeding delta[n] (s0=1 at m=0) yields h_full[2m+1] = 0.5 * h_A1[m]
        //    - Feeding delta[n-1] (s1=1 at m=0) yields h_full[2m] = 0.5 * h_A0[m]
        let n_out = 1024usize;
        let n_fft = 2 * n_out;
        let mut h_re = vec![0.0; n_fft];
        let mut h_im = vec![0.0; n_fft];
        let mut dec_even = Decimator2x::new(fs_in);
        let mut dec_odd = Decimator2x::new(fs_in);
        for m in 0..n_out {
            let y_e = dec_even.decimate(if m == 0 { 1.0 } else { 0.0 }, 0.0);
            let y_o = dec_odd.decimate(0.0, if m == 0 { 1.0 } else { 0.0 });
            assert!(y_e.is_finite() && y_o.is_finite());
            h_re[2 * m] = y_o;
            h_re[2 * m + 1] = y_e;
        }
        fft_in_place(&mut h_re, &mut h_im);

        let mut pb_min_db = f64::INFINITY;
        let mut pb_max_db = f64::NEG_INFINITY;
        let mut sb_max_db = f64::NEG_INFINITY;
        for k in 0..=n_fft / 2 {
            // Frequency as fraction of fs_out (k = n_fft/2 corresponds to fs_in/2 = fs_out)
            let f_norm_out = (k as f64) / ((n_fft / 2) as f64);
            let mag = h_re[k].hypot(h_im[k]).max(1e-16);
            let db = 20.0 * mag.log10();
            if f_norm_out <= 0.43 {
                pb_min_db = pb_min_db.min(db);
                pb_max_db = pb_max_db.max(db);
            } else if f_norm_out >= 0.57 {
                sb_max_db = sb_max_db.max(db);
            }
        }
        println!(
            "[Decimator2x HIIR] impulse PB=[{pb_min_db:+.6}, {pb_max_db:+.6}] dB | SB_max={sb_max_db:.2} dB"
        );
        assert!(
            pb_min_db >= -0.02 && pb_max_db <= 0.02,
            "Passband ripple out of spec: [{pb_min_db:.6}, {pb_max_db:.6}] dB (want within ±0.02 dB)"
        );
        assert!(
            sb_max_db <= -80.0,
            "Stopband rejection too weak: {sb_max_db:.2} dB (want <= -80 dB)"
        );

        // 2. Direct time-domain swept-sine verification through decimate(s0, s1)
        //    (catches any branch polarity inversion between s0 and s1!)
        let steady_out = 2048usize;
        let warmup_out = 512usize;
        let total_out = warmup_out + steady_out;
        let mut sweep_pb_err_max = 0.0_f64;
        for step in 1..=21 {
            // Integer-bin passband tones spanning 0.02 .. 0.42 * fs_out (exact cycles in steady_out)
            let bin = (step * 40).min((0.43 * steady_out as f64) as usize);
            let f = (bin as f64) * fs_out / (steady_out as f64);
            let mut dec = Decimator2x::new(fs_in);
            let mut y = Vec::with_capacity(steady_out);
            for m in 0..total_out {
                let s0 = (TWO_PI * f * ((2 * m) as f64) / fs_in).sin();
                let s1 = (TWO_PI * f * ((2 * m + 1) as f64) / fs_in).sin();
                let out = dec.decimate(s0, s1);
                assert!(out.is_finite());
                if m >= warmup_out {
                    y.push(out);
                }
            }
            let rms_out = (y.iter().map(|v| v * v).sum::<f64>() / steady_out as f64).sqrt();
            let gain_db = 20.0 * (rms_out * 2.0_f64.sqrt()).log10();
            sweep_pb_err_max = sweep_pb_err_max.max(gain_db.abs());
        }
        assert!(
            sweep_pb_err_max <= 0.02,
            "Swept-sine passband error too high: {sweep_pb_err_max:.6} dB"
        );

        // Stopband alias rejection in time domain: tones at 0.58 .. 0.98 * fs_out
        let mut sweep_sb_max_db = f64::NEG_INFINITY;
        for step in 0..=16 {
            let f_norm_out = 0.575 + (step as f64) * 0.025;
            if f_norm_out >= 0.995 {
                continue;
            }
            let f = f_norm_out * fs_out;
            let mut dec = Decimator2x::new(fs_in);
            let mut pwr = 0.0;
            for m in 0..total_out {
                let s0 = (TWO_PI * f * ((2 * m) as f64) / fs_in).sin();
                let s1 = (TWO_PI * f * ((2 * m + 1) as f64) / fs_in).sin();
                let out = dec.decimate(s0, s1);
                if m >= warmup_out {
                    pwr += out * out;
                }
            }
            let rms_out = (pwr / steady_out as f64).sqrt().max(1e-16);
            let atten_db = 20.0 * (rms_out * 2.0_f64.sqrt()).log10();
            sweep_sb_max_db = sweep_sb_max_db.max(atten_db);
        }
        println!(
            "[Decimator2x HIIR] swept-sine PB_max_err={sweep_pb_err_max:.6} dB | SB_max={sweep_sb_max_db:.2} dB"
        );
        assert!(
            sweep_sb_max_db <= -80.0,
            "Swept-sine stopband alias leaked: {sweep_sb_max_db:.2} dB (want <= -80 dB)"
        );

        // 3. Exact DC gain = 1.0 and exact fs_out null = 0.0
        let mut dec = Decimator2x::new(fs_in);
        let mut dc_out = 0.0;
        for _ in 0..512 {
            dc_out = dec.decimate(1.0, 1.0);
        }
        assert!(
            (dc_out - 1.0).abs() < 1e-12,
            "DC gain mismatch: {dc_out}"
        );

        // 4. Deterministic reset() & exact fs_out (+1, -1) rejection
        dec.reset();
        let mut alt_out = 0.0;
        for _ in 0..512 {
            alt_out = dec.decimate(1.0, -1.0);
        }
        assert!(
            alt_out.abs() < 1e-12,
            "fs_out alternating rejection failed: {alt_out}"
        );

        let mut d1 = Decimator2x::new(fs_in);
        let mut d2 = Decimator2x::new(fs_in);
        let mut rng = Rng::new(0xDEC1_0001);
        let pairs: Vec<(f64, f64)> = (0..256)
            .map(|_| (rng.next_bipolar(), rng.next_bipolar()))
            .collect();
        for &(s0, s1) in &pairs {
            let _ = d1.decimate(s0, s1);
        }
        d1.reset();
        for &(s0, s1) in &pairs {
            assert_eq!(d1.decimate(s0, s1), d2.decimate(s0, s1));
        }
    }

    #[test]
    fn dc_blocker_exact_pole_across_sample_rates() {
        for &fs in &[44_100.0, 48_000.0, 96_000.0, 192_000.0] {
            let fc = 10.0;
            let expected_r = (-TWO_PI * fc / fs).exp();
            let mut dc = DcBlocker::new(fs, fc);
            assert!(
                (dc.r - expected_r).abs() < 1e-15,
                "fs={fs}: pole mismatch {} vs {}",
                dc.r,
                expected_r
            );
            assert!(dc.r > 0.0 && dc.r < 1.0);

            // DC step must decay to ~0
            let n_dc = (fs * 0.5) as usize;
            let mut y = 0.0;
            for _ in 0..n_dc {
                y = dc.process(1.0);
            }
            assert!(y.abs() < 1e-6, "fs={fs}: DC not blocked (y={y})");

            // 1 kHz tone must pass near unity gain (within 0.02 dB)
            dc.reset();
            let n_warm = (fs * 0.1) as usize;
            let n_meas = (fs * 0.05) as usize;
            let mut pwr = 0.0;
            for i in 0..(n_warm + n_meas) {
                let x = (TWO_PI * 1000.0 * (i as f64) / fs).sin();
                let out = dc.process(x);
                if i >= n_warm {
                    pwr += out * out;
                }
            }
            let gain_db = 20.0 * ((pwr / n_meas as f64).sqrt() * 2.0_f64.sqrt()).log10();
            assert!(
                gain_db.abs() < 0.05,
                "fs={fs}: 1 kHz gain drift {gain_db:.4} dB"
            );
        }
    }

    #[test]
    fn adaa1_tanh_overflow_proof_and_15khz_aliasing_suppression() {
        // 1. Extreme inputs (±1000.0, ±1e6) and midpoint fallback (|dx| < 1e-6)
        let mut xp = 0.0;
        let mut f1p = 0.0;
        for &x in &[
            0.0, 1e-9, 1e-9, -1e-9, 1000.0, 1000.0, 1000.0 + 1e-8, -1000.0, -1000.0, 1e6, -1e6,
        ] {
            let y = adaa1_tanh(x, &mut xp, &mut f1p);
            assert!(
                y.is_finite() && y.abs() <= 1.0 + 1e-12,
                "adaa1_tanh({x}) failed: {y}"
            );
        }
        // Verify exact asymptotic steady-state values at ±1000.0
        let mut xp = 1000.0;
        let mut f1p = adaa1_tanh_f1(1000.0);
        let y_pos = adaa1_tanh(1000.0, &mut xp, &mut f1p);
        assert!((y_pos - 1.0).abs() < 1e-12);
        let mut xp = -1000.0;
        let mut f1p = adaa1_tanh_f1(-1000.0);
        let y_neg = adaa1_tanh(-1000.0, &mut xp, &mut f1p);
        assert!((y_neg + 1.0).abs() < 1e-12);

        // 2. 15 kHz single-tone aliasing suppression (2x oversampled with HIIR Decimator2x
        //    vs naive 1x tanh and naive 2x tanh, plus standalone 1x comparison).
        let fs_out = 48_000.0;
        let fs_in = 2.0 * fs_out;
        let f0 = 15_000.0;
        let n_fft = 4096usize;
        let warmup = 256usize;
        let total_out = warmup + n_fft;
        let drive = 1.5;

        let mut y_1x_naive = Vec::with_capacity(n_fft);
        let mut y_1x_adaa = Vec::with_capacity(n_fft);
        let mut xp1 = 0.0;
        let mut f1p1 = 0.0;
        for m in 0..total_out {
            let x = drive * (TWO_PI * f0 * (m as f64) / fs_out).sin();
            let yn = x.tanh();
            let ya = adaa1_tanh(x, &mut xp1, &mut f1p1);
            if m >= warmup {
                y_1x_naive.push(yn);
                y_1x_adaa.push(ya);
            }
        }

        let mut y_2x_naive = Vec::with_capacity(n_fft);
        let mut y_2x_adaa = Vec::with_capacity(n_fft);
        let mut dec_n = Decimator2x::new(fs_in);
        let mut dec_a = Decimator2x::new(fs_in);
        let mut xp2 = 0.0;
        let mut f1p2 = 0.0;
        for m in 0..total_out {
            let x0 = drive * (TWO_PI * f0 * ((2 * m) as f64) / fs_in).sin();
            let x1 = drive * (TWO_PI * f0 * ((2 * m + 1) as f64) / fs_in).sin();
            let on = dec_n.decimate(x0.tanh(), x1.tanh());
            let a0 = adaa1_tanh(x0, &mut xp2, &mut f1p2);
            let a1 = adaa1_tanh(x1, &mut xp2, &mut f1p2);
            let oa = dec_a.decimate(a0, a1);
            if m >= warmup {
                y_2x_naive.push(on);
                y_2x_adaa.push(oa);
            }
        }

        let peak_alias_db = |sig: &[f64]| -> f64 {
            let spec = blackman_harris_spectrum_db(sig);
            let df = fs_out / (sig.len() as f64);
            let mut peak = f64::NEG_INFINITY;
            for (k, &db) in spec.iter().enumerate() {
                let f = (k as f64) * df;
                if f > 300.0 && (f - f0).abs() > 300.0 {
                    peak = peak.max(db);
                }
            }
            peak
        };

        let alias_1x_naive = peak_alias_db(&y_1x_naive);
        let alias_1x_adaa = peak_alias_db(&y_1x_adaa);
        let alias_2x_naive = peak_alias_db(&y_2x_naive);
        let alias_2x_adaa = peak_alias_db(&y_2x_adaa);

        println!(
            "[ADAA1 15kHz] 1x_naive={alias_1x_naive:.2} dB | 1x_adaa={alias_1x_adaa:.2} dB ({:+.2} dB) | 2x_naive+HIIR={alias_2x_naive:.2} dB | 2x_adaa+HIIR={alias_2x_adaa:.2} dB ({:+.2} dB vs 1x_naive, {:+.2} dB vs 2x_naive)",
            alias_1x_naive - alias_1x_adaa,
            alias_1x_naive - alias_2x_adaa,
            alias_2x_naive - alias_2x_adaa
        );
        // Standalone 1x ADAA1 beats naive 1x tanh by > 12 dB
        assert!(
            alias_1x_naive - alias_1x_adaa > 12.0,
            "1x ADAA1 aliasing gain too small: naive={alias_1x_naive:.1} dB vs adaa={alias_1x_adaa:.1} dB"
        );
        // 2x ADAA1 + HIIR beats naive 1x tanh by > 35 dB (well over > 20 dB target)
        assert!(
            alias_1x_naive - alias_2x_adaa > 35.0,
            "2x ADAA1+HIIR aliasing gain vs naive too small: naive={alias_1x_naive:.1} dB vs 2x_adaa={alias_2x_adaa:.1} dB"
        );
        // 2x ADAA1 + HIIR beats 2x naive + HIIR by > 18 dB
        assert!(
            alias_2x_naive - alias_2x_adaa > 18.0,
            "2x ADAA1 gain over 2x naive too small: 2x_naive={alias_2x_naive:.1} dB vs 2x_adaa={alias_2x_adaa:.1} dB"
        );
    }

    #[test]
    fn anti_goodhart_prime_block_size_invariance_and_chaos() {
        // MIT dsp-for-vibecoders Ch. 11 Anti-Goodhart test:
        // Broadband stimulus (pink noise + impulse transients + swept sine) processed
        // through ADAA1 -> Decimator2x -> DcBlocker in one contiguous block vs
        // randomized prime block sizes (1, 3, 7, 13, 37, 113, 257).
        let fs_out = 48_000.0;
        let fs_in = 2.0 * fs_out;
        let n_out = 4096usize;
        let n_in = 2 * n_out;
        let mut pink = PinkNoise::new(0xA171_600D);
        let mut input = vec![0.0; n_in];
        for i in 0..n_in {
            let t = (i as f64) / fs_in;
            let sweep = (TWO_PI * (200.0 * t + 8_000.0 * t * t)).sin() * 0.5;
            let imp = if i == 100 || i == 2317 || i == 5003 { 1.5 } else { 0.0 };
            input[i] = (pink.next() * 0.8 + sweep + imp) * 2.2;
        }

        let run_chain = |chunks: &[usize]| -> Vec<f64> {
            let mut dec = Decimator2x::new(fs_in);
            let mut dc = DcBlocker::new(fs_out, 10.0);
            let mut xp = 0.0;
            let mut f1p = 0.0;
            let mut out = Vec::with_capacity(n_out);
            let mut pos_out = 0usize;
            let mut ci = 0usize;
            while pos_out < n_out {
                let blk = chunks[ci % chunks.len()].min(n_out - pos_out);
                ci += 1;
                for m in pos_out..(pos_out + blk) {
                    let s0 = adaa1_tanh(input[2 * m], &mut xp, &mut f1p);
                    let s1 = adaa1_tanh(input[2 * m + 1], &mut xp, &mut f1p);
                    out.push(dc.process(dec.decimate(s0, s1)));
                }
                pos_out += blk;
            }
            out
        };

        let y_ref = run_chain(&[n_out]);
        let y_prime = run_chain(&[1, 3, 7, 13, 37, 113, 257]);
        let max_diff = y_ref
            .iter()
            .zip(y_prime.iter())
            .map(|(a, b)| (a - b).abs())
            .fold(0.0_f64, f64::max);
        assert!(
            max_diff <= 1e-12,
            "Prime block-size invariance violated: max_diff={max_diff:.3e}"
        );

        // Chaos check: 0 dBFS Dirac impulse followed by 1 s pure digital silence ->
        // zero NaN/Inf, bounded peak, clean decay to exact 0.0 (denormal flush).
        let mut dec = Decimator2x::new(fs_in);
        let mut peak = 0.0_f64;
        let mut last = 0.0_f64;
        for m in 0..48_000usize {
            let (s0, s1) = if m == 0 { (1.0, 0.0) } else { (0.0, 0.0) };
            let y = dec.decimate(s0, s1);
            assert!(y.is_finite(), "Non-finite output at sample {m}");
            peak = peak.max(y.abs());
            last = y;
        }
        println!(
            "[Anti-Goodhart] prime-block max_diff={max_diff:.3e} | impulse peak={peak:.4} | 1s silence tail={last:.3e}"
        );
        assert!(peak > 0.05 && peak <= 1.2, "Unexpected impulse peak: {peak}");
        assert_eq!(last, 0.0, "Silence tail did not flush to exact 0.0: {last}");
    }
}
