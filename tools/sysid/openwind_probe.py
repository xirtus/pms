"""Offline Visco-Thermal Bore-Impedance Benchmark Probe (Benade / Keefe / Chaigne / OpenWInD).

Cleanroom pure-NumPy/SciPy Transfer Matrix Method (TMM) with exact Zwikker-Kosten
Bessel-ratio visco-thermal propagation constant Gamma(f, r) and characteristic
impedance Z_c(f, r), exact spherical-wave conical frustum matrices, and strictly
passive Caussé / Levine-Schwinger radiation impedance Z_rad(f, r_bell).

Zero GPL code linked. If the optional ``openwind`` package is installed, it is
detected and reported in the diagnostic metadata while keeping the cleanroom TMM
backend deterministic and offline-reproducible.

CLI:
    uv run --with numpy --with scipy python3 -m tools.sysid.openwind_probe --all --out-json /tmp/openwind_probe.json
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.signal import find_peaks
from scipy.special import jve, struve

# Standard dry air at 20 C, 1 atm (Benade / Chaigne & Kergomard)
DEFAULT_TEMP_C = 20.0
GAMMA_AIR = 1.402
PRANDTL = 0.710
MU_20C = 1.813e-5  # Pa * s


def air_constants(temp_c: float = DEFAULT_TEMP_C) -> Tuple[float, float, float]:
    """Return ``(c0, rho, mu)`` for dry air at ``temp_c`` degrees Celsius."""
    t_ratio = (273.15 + temp_c) / 293.15
    c0 = 331.3 * math.sqrt(1.0 + temp_c / 273.15)
    rho = 1.2929 * (273.15 / (273.15 + temp_c))
    # Sutherland-like power law for dynamic viscosity of air
    mu = MU_20C * (t_ratio ** 0.76)
    return c0, rho, mu


def detect_openwind_backend() -> Dict[str, object]:
    """Check whether optional ``openwind`` package is available (never required)."""
    try:
        import openwind  # type: ignore[import-not-found]

        return {"available": True, "version": getattr(openwind, "__version__", "unknown")}
    except Exception:
        return {"available": False, "version": None}


@dataclass(frozen=True)
class BoreSegment:
    """One cylindrical (``r1 == r2``) or conical frustum (``r1 != r2``) bore segment."""

    length: float  # meters (> 0)
    r1: float  # input radius in meters (> 0)
    r2: float  # output radius in meters (> 0)
    label: str = ""

    @property
    def is_cylinder(self) -> bool:
        return abs(self.r2 - self.r1) <= 1e-7 * max(self.r1, self.r2, 1e-6)


@dataclass(frozen=True)
class InstrumentBore:
    """Canonical wind-instrument bore geometry definition in SI meters."""

    name: str
    family: str  # "brass" | "woodwind_cyl" | "woodwind_cone"
    description: str
    segments: Tuple[BoreSegment, ...]
    radiation: str = "unflanged"  # "unflanged" | "flanged"
    expected_series: str = "all"  # "all" | "odd"
    expected_fundamental_hz: Optional[float] = None

    @property
    def total_length(self) -> float:
        return sum(seg.length for seg in self.segments)

    @property
    def input_radius(self) -> float:
        return self.segments[0].r1

    @property
    def bell_radius(self) -> float:
        return self.segments[-1].r2


@dataclass
class ImpedancePeak:
    f_hz: float
    z_mag_ohm: float
    z_db: float  # 20 * log10(|Z_in| / Z_0_input)
    q_factor: float


@dataclass
class HarmonicityReport:
    expected_series: str
    fundamental_hz: float
    ratios: List[float]
    target_ratios: List[int]
    max_rel_error_pct: float
    mean_rel_error_pct: float


@dataclass
class BoreProbeResult:
    instrument: str
    family: str
    backend: str
    openwind_available: bool
    total_length_m: float
    input_radius_m: float
    bell_radius_m: float
    z0_input_ohm: float
    radiation: str
    freq_min_hz: float
    freq_max_hz: float
    n_freqs: int
    passive: bool
    min_re_z_ohm: float
    has_nan_or_inf: bool
    f_cutoff_hz: float
    f_horn_cutoff_hz: float
    top_peaks: List[ImpedancePeak]
    harmonicity: HarmonicityReport
    notes: str = ""
    extra: Dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def _expand_bessel_bell(
    length: float,
    r_start: float,
    r_end: float,
    alpha: float,
    n_segments: int = 32,
    label_prefix: str = "bell",
) -> List[BoreSegment]:
    """Discretize a smooth flaring bell profile ``r(x)`` into conical frusta.

    Uses a normalized exponential-flare curve controlled by ``alpha``:
    - smaller ``alpha`` (~2.0): long, wide, gentle flugelhorn-like flare (lower cutoff)
    - larger ``alpha`` (~4.5): rapid trumpet-like exponential flare (higher cutoff)
    """
    xs = np.linspace(0.0, length, n_segments + 1)
    u = xs / length
    # Smooth exponential profile matching r_start at u=0 and r_end at u=1
    if abs(alpha) < 1e-6:
        radii = r_start + (r_end - r_start) * u
    else:
        radii = r_start + (r_end - r_start) * (np.exp(alpha * u) - 1.0) / (np.exp(alpha) - 1.0)
    segs: List[BoreSegment] = []
    for i in range(n_segments):
        segs.append(
            BoreSegment(
                length=float(xs[i + 1] - xs[i]),
                r1=float(radii[i]),
                r2=float(radii[i + 1]),
                label=f"{label_prefix}_{i}",
            )
        )
    return segs


def _build_bb_flugelhorn() -> InstrumentBore:
    """B-flat flugelhorn: deep conical mouthpiece, wide expanding cone, ~0.15 m bell."""
    segs: List[BoreSegment] = [
        # Deep conical mouthpiece cup -> throat -> tapered backbore
        BoreSegment(0.018, 0.0085, 0.0021, "mp_cup"),
        BoreSegment(0.012, 0.0021, 0.0021, "mp_throat"),
        BoreSegment(0.038, 0.0021, 0.0052, "mp_backbore"),
        # Wide expanding conical leadpipe & main bore (~10.4 -> 22.0 mm dia)
        BoreSegment(0.280, 0.0052, 0.0068, "leadpipe"),
        BoreSegment(0.320, 0.0068, 0.0086, "main_cone_1"),
        BoreSegment(0.280, 0.0086, 0.0110, "main_cone_2"),
    ]
    # Long, gradual bell flare to ~150 mm diameter (radius 0.075 m)
    segs.extend(_expand_bessel_bell(0.415, 0.0110, 0.0750, alpha=2.0, n_segments=32, label_prefix="bell"))
    return InstrumentBore(
        name="bb_flugelhorn",
        family="brass",
        description="Bb flugelhorn (deep conical mouthpiece, wide conical bore, ~150 mm gentle bell)",
        segments=tuple(segs),
        radiation="unflanged",
        expected_series="all",
        expected_fundamental_hz=116.5,
    )


def _build_bb_trumpet() -> InstrumentBore:
    """B-flat trumpet: cylindrical leadpipe/main tubing (11.66 mm bore) + rapid bell flare."""
    segs: List[BoreSegment] = [
        # Shallower cup mouthpiece -> tight throat -> backbore
        BoreSegment(0.014, 0.0080, 0.00185, "mp_cup"),
        BoreSegment(0.010, 0.00185, 0.00185, "mp_throat"),
        BoreSegment(0.056, 0.00185, 0.00440, "mp_backbore"),
        # Venturi leadpipe transitioning into ML cylindrical bore
        BoreSegment(0.250, 0.00440, 0.00583, "leadpipe"),
        # Long cylindrical valve/tuning section (11.66 mm diameter)
        BoreSegment(0.715, 0.00583, 0.00583, "main_cyl"),
    ]
    # Rapid exponential bell flare to ~123 mm diameter (radius 0.0615 m)
    segs.extend(_expand_bessel_bell(0.355, 0.00583, 0.0615, alpha=4.8, n_segments=32, label_prefix="bell"))
    return InstrumentBore(
        name="bb_trumpet",
        family="brass",
        description="Bb trumpet (ML cylindrical tubing, rapid exponential ~123 mm bell flare)",
        segments=tuple(segs),
        radiation="unflanged",
        expected_series="all",
        expected_fundamental_hz=116.5,
    )


def _build_bb_clarinet() -> InstrumentBore:
    """B-flat clarinet: cylindrical ~14.6 mm bore (closed-open odd-harmonic series)."""
    segs: List[BoreSegment] = [
        BoreSegment(0.580, 0.0073, 0.0073, "main_cyl_14p6mm"),
    ]
    # Small clarinet bell flare (kept modest so odd-harmonic cylinder acoustics stay clean)
    segs.extend(_expand_bessel_bell(0.045, 0.0073, 0.0220, alpha=2.8, n_segments=8, label_prefix="bell"))
    return InstrumentBore(
        name="bb_clarinet",
        family="woodwind_cyl",
        description="Bb clarinet (cylindrical ~14.6 mm bore, closed-open 1:3:5:7 odd harmonics)",
        segments=tuple(segs),
        radiation="unflanged",
        expected_series="odd",
        expected_fundamental_hz=135.0,
    )


def _build_alto_sax() -> InstrumentBore:
    """Alto saxophone: ~4.5 deg included-angle conical bore, full harmonic series."""
    segs: List[BoreSegment] = [
        # Mouthpiece chamber compensating for the missing cone apex volume
        BoreSegment(0.055, 0.0068, 0.0062, "mp_chamber"),
        # Conical neck + body (~4.5 deg included angle)
        BoreSegment(0.840, 0.0062, 0.0405, "conical_body"),
    ]
    segs.extend(_expand_bessel_bell(0.095, 0.0405, 0.0580, alpha=1.8, n_segments=12, label_prefix="bell"))
    return InstrumentBore(
        name="alto_sax",
        family="woodwind_cone",
        description="Alto saxophone (~4.5 deg conical flare, full 1:2:3:4 harmonic series)",
        segments=tuple(segs),
        radiation="unflanged",
        expected_series="all",
        expected_fundamental_hz=155.0,
    )


def _build_tenor_sax() -> InstrumentBore:
    """Tenor saxophone: larger conical bore with lower pedal/register resonances."""
    segs: List[BoreSegment] = [
        # Mouthpiece chamber compensating for the missing cone apex volume
        BoreSegment(0.070, 0.0080, 0.0074, "mp_chamber"),
        BoreSegment(1.160, 0.0074, 0.0550, "conical_body"),
    ]
    segs.extend(_expand_bessel_bell(0.125, 0.0550, 0.0740, alpha=1.8, n_segments=12, label_prefix="bell"))
    return InstrumentBore(
        name="tenor_sax",
        family="woodwind_cone",
        description="Tenor saxophone (larger conical bore, lower pedal/register resonances)",
        segments=tuple(segs),
        radiation="unflanged",
        expected_series="all",
        expected_fundamental_hz=115.0,
    )


CANONICAL_BORES: Dict[str, InstrumentBore] = {
    "bb_flugelhorn": _build_bb_flugelhorn(),
    "bb_trumpet": _build_bb_trumpet(),
    "bb_clarinet": _build_bb_clarinet(),
    "alto_sax": _build_alto_sax(),
    "tenor_sax": _build_tenor_sax(),
}


def visco_thermal_params(
    freqs_hz: np.ndarray,
    radius_m: float,
    temp_c: float = DEFAULT_TEMP_C,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Exact Zwikker-Kosten visco-thermal ``(Gamma, Z_c, r_v, r_t)`` for radius ``r``.

    Uses exponentially scaled Bessel functions ``scipy.special.jve`` so the ratio
    ``J_1(z) / J_0(z)`` is numerically exact and overflow-free across all shear-wave
    numbers ``r_v`` from narrow throats to wide bells.
    """
    c0, rho, mu = air_constants(temp_c)
    omega = 2.0 * np.pi * freqs_hz
    area = math.pi * radius_m * radius_m

    # Dimensionless Stokes/Kirchhoff boundary-layer numbers
    r_v = radius_m * np.sqrt(omega * rho / mu)
    r_t = r_v * math.sqrt(PRANDTL)

    # Complex argument z = r * sqrt(-j) = r * exp(-j * pi / 4) for e^{+j*omega*t}
    rot = np.exp(-1j * np.pi / 4.0)
    z_v = r_v * rot
    z_t = r_t * rot

    # Exact ratio J1(z)/J0(z) without exponential overflow
    f_v = (2.0 / z_v) * (jve(1, z_v) / jve(0, z_v))
    f_t = (2.0 / z_t) * (jve(1, z_t) / jve(0, z_t))

    z_series = (1j * omega * rho) / (area * (1.0 - f_v))
    y_shunt = (1j * omega * area / (rho * c0 * c0)) * (1.0 + (GAMMA_AIR - 1.0) * f_t)

    gamma = np.sqrt(z_series * y_shunt)
    z_c = np.sqrt(z_series / y_shunt)

    # Enforce passive branch: Re(Gamma) >= 0 and Re(Z_c) >= 0
    neg_g = np.real(gamma) < 0.0
    if np.any(neg_g):
        gamma = np.where(neg_g, -gamma, gamma)
    neg_z = np.real(z_c) < 0.0
    if np.any(neg_z):
        z_c = np.where(neg_z, -z_c, z_c)

    return gamma, z_c, r_v, r_t


def radiation_impedance(
    freqs_hz: np.ndarray,
    bell_radius_m: float,
    mode: str = "unflanged",
    temp_c: float = DEFAULT_TEMP_C,
) -> np.ndarray:
    """Strictly passive radiation impedance ``Z_rad(f, r_bell)``.

    - ``"flanged"``: exact Rayleigh circular piston in infinite baffle using
      ``J_1(2ka)/(ka)`` and Struve ``H_1(2ka)/(ka)``.
    - ``"unflanged"``: smooth Caussé / Levine-Schwinger passive formulation matching
      the exact low-``ka`` resistance ``(ka)^2 / 4``, exact end correction
      ``0.6133 * a``, and high-``ka`` plane-wave asymptote ``Z_0``.
    """
    c0, rho, _ = air_constants(temp_c)
    area = math.pi * bell_radius_m * bell_radius_m
    z0 = rho * c0 / area
    ka = (2.0 * np.pi * freqs_hz / c0) * bell_radius_m
    ka_safe = np.maximum(ka, 1e-12)

    two_ka = 2.0 * ka_safe
    # Exact flanged radiation resistance and reactance
    r_flanged = np.maximum(1.0 - (jve(1, two_ka) / ka_safe), 0.0)
    x_flanged = struve(1, two_ka) / ka_safe

    if mode == "flanged":
        return z0 * (r_flanged + 1j * x_flanged)
    if mode == "unflanged":
        # Low-ka blend: 0.5 -> (ka)^2 / 4 (Levine-Schwinger); high-ka blend: 1.0 -> Z_0
        r_weight = (1.0 + 0.25 * ka_safe * ka_safe) / (2.0 + 0.25 * ka_safe * ka_safe)
        r_unfl = np.maximum(r_weight * r_flanged, 0.0)
        # End-correction scaling: 0.6133 / (8 / (3*pi)) = 0.7225
        x_scale = 0.6133 / (8.0 / (3.0 * math.pi))
        x_unfl = x_scale * x_flanged
        return z0 * (r_unfl + 1j * x_unfl)
    raise ValueError(f"Unknown radiation mode: {mode!r}")


def segment_transfer_matrix(
    freqs_hz: np.ndarray,
    seg: BoreSegment,
    temp_c: float = DEFAULT_TEMP_C,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute exact 2x2 transfer matrix entries ``(A, B, C, D)`` for ``seg``.

    Uses exact uniform transmission-line matrices for cylinders and exact
    spherical-wave change-of-basis ``T(x1)^-1 @ M_line @ T(x2)`` for conical
    frusta (guaranteed ``det(M) == 1`` identically).
    """
    length = seg.length
    if seg.is_cylinder:
        r_mid = 0.5 * (seg.r1 + seg.r2)
        gamma, z_c, _, _ = visco_thermal_params(freqs_hz, r_mid, temp_c)
        gl = gamma * length
        ch = np.cosh(gl)
        sh = np.sinh(gl)
        return ch, z_c * sh, sh / z_c, ch

    # Conical frustum: exact spherical-wave coordinates
    r1, r2 = seg.r1, seg.r2
    r_mid = math.sqrt(r1 * r2)
    gamma, z_c_mid, _, _ = visco_thermal_params(freqs_hz, r_mid, temp_c)
    s_mid = math.pi * r_mid * r_mid
    s1 = math.pi * r1 * r1
    s2 = math.pi * r2 * r2
    z_w = z_c_mid * s_mid  # specific acoustic wave impedance

    x1 = r1 * length / (r2 - r1)
    x2 = x1 + length
    gl = gamma * length
    ch = np.cosh(gl)
    sh = np.sinh(gl)

    inv_gx1 = 1.0 / (gamma * x1)
    inv_gx2 = 1.0 / (gamma * x2)

    # Exact expansion of T(x1)^-1 @ [[ch, sh], [sh, ch]] @ T(x2)
    ratio = x2 / x1
    inv_ratio = x1 / x2

    a = ratio * ch - inv_gx1 * sh
    b = (z_w * x2 / (s2 * x1)) * sh
    c = (s1 / (z_w * x1 * x1)) * (
        (x2 - 1.0 / (gamma * gamma * x2)) * sh + (x1 / gamma - x2 / gamma) * ch
    )
    # Simplify via matrix factors directly to guarantee numerical stability & det == 1
    t2_10 = -1.0 / gamma
    t2_11 = z_w * x2 / s2
    t1i_00 = 1.0 / x1
    t1i_10 = s1 / (z_w * gamma * x1 * x1)
    t1i_11 = s1 / (z_w * x1)

    m00 = ch * x2 + sh * t2_10
    m01 = sh * t2_11
    m10 = sh * x2 + ch * t2_10
    m11 = ch * t2_11

    a = t1i_00 * m00
    b = t1i_00 * m01
    c = t1i_10 * m00 + t1i_11 * m10
    d = t1i_10 * m01 + t1i_11 * m11
    _ = inv_ratio  # keep algebraic symmetry documented
    return a, b, c, d


def compute_input_impedance(
    bore: InstrumentBore,
    freqs_hz: np.ndarray,
    temp_c: float = DEFAULT_TEMP_C,
) -> np.ndarray:
    """Compute complex input impedance ``Z_in(f)`` in acoustic Ohms by TMM cascade."""
    z_load = radiation_impedance(freqs_hz, bore.bell_radius, mode=bore.radiation, temp_c=temp_c)

    # Propagate load impedance backwards from bell to mouthpiece/input:
    # Z_in = (A * Z_load + B) / (C * Z_load + D)
    z = z_load.copy()
    for seg in reversed(bore.segments):
        a, b, c, d = segment_transfer_matrix(freqs_hz, seg, temp_c=temp_c)
        z = (a * z + b) / (c * z + d)
    return z


def webster_horn_cutoff_hz(bore: InstrumentBore, temp_c: float = DEFAULT_TEMP_C) -> float:
    """Estimate maximum Webster horn flare cutoff frequency ``(c/2pi)*sqrt(r''/r)``."""
    c0, _, _ = air_constants(temp_c)
    xs = [0.0]
    rs = [bore.segments[0].r1]
    for seg in bore.segments:
        xs.append(xs[-1] + seg.length)
        rs.append(seg.r2)
    x_arr = np.asarray(xs, dtype=np.float64)
    r_arr = np.asarray(rs, dtype=np.float64)
    if len(x_arr) < 4:
        return 0.0

    # Local quadratic curvature estimate using non-uniform central differences
    fc_vals: List[float] = []
    for i in range(1, len(x_arr) - 1):
        h1 = x_arr[i] - x_arr[i - 1]
        h2 = x_arr[i + 1] - x_arr[i]
        if h1 <= 1e-6 or h2 <= 1e-6:
            continue
        r_pp = 2.0 * (
            (r_arr[i + 1] - r_arr[i]) / h2 - (r_arr[i] - r_arr[i - 1]) / h1
        ) / (h1 + h2)
        if r_pp > 0.0 and r_arr[i] > 1e-6:
            fc_vals.append((c0 / (2.0 * math.pi)) * math.sqrt(r_pp / r_arr[i]))
    if not fc_vals:
        return 0.0
    # 90th percentile ignores tiny single-segment discretization kinks
    return float(np.percentile(np.asarray(fc_vals), 90.0))


def estimate_radiation_cutoff_hz(
    freqs_hz: np.ndarray,
    z_in: np.ndarray,
    z0_input: float,
    peaks: Sequence[ImpedancePeak],
) -> float:
    """Estimate effective acoustic radiation cutoff frequency from ``|Z_in(f)|``.

    Linearly interpolates the upper envelope of resonant peaks where it crosses
    12 dB below the strongest peak (clamped at >= +6 dB above ``Z_0``), giving a
    smooth, continuous radiation rolloff frequency free of mode quantization.
    """
    if not peaks:
        return float(freqs_hz[-1])
    z_db = 20.0 * np.log10(np.maximum(np.abs(z_in), 1e-12) / z0_input)
    max_peak_db = max(p.z_db for p in peaks)
    thresh_db = max(6.0, max_peak_db - 12.0)

    df = float(freqs_hz[1] - freqs_hz[0]) if len(freqs_hz) > 1 else 1.0
    all_idx, _ = find_peaks(z_db, prominence=0.8, distance=max(3, int(round(20.0 / df))))
    if len(all_idx) < 2:
        return float(max(peaks, key=lambda p: p.f_hz).f_hz)

    pk_f = freqs_hz[all_idx]
    pk_db = z_db[all_idx]
    # Walk backwards from high frequency to find the last crossing of thresh_db
    for k in range(len(all_idx) - 1, 0, -1):
        if pk_db[k - 1] >= thresh_db > pk_db[k]:
            denom = pk_db[k - 1] - pk_db[k]
            frac = (pk_db[k - 1] - thresh_db) / denom if abs(denom) > 1e-12 else 0.0
            return float(pk_f[k - 1] + frac * (pk_f[k] - pk_f[k - 1]))
    # If envelope stays above threshold across the band, return highest peak
    above = pk_f[pk_db >= thresh_db]
    return float(above[-1]) if len(above) > 0 else float(pk_f[0])


def extract_top_peaks(
    freqs_hz: np.ndarray,
    z_in: np.ndarray,
    z0_input: float,
    top_k: int = 8,
) -> List[ImpedancePeak]:
    """Find up to ``top_k`` prominent ``|Z_in(f)|`` peaks with ``-3 dB`` Q-factor."""
    z_mag = np.abs(z_in)
    z_db = 20.0 * np.log10(np.maximum(z_mag, 1e-12) / z0_input)
    df = float(freqs_hz[1] - freqs_hz[0]) if len(freqs_hz) > 1 else 1.0
    min_dist = max(3, int(round(30.0 / df)))

    idx, _ = find_peaks(z_db, prominence=1.5, distance=min_dist)
    if len(idx) == 0:
        idx = np.array([int(np.argmax(z_db))])

    # Select top_k by magnitude, then return sorted by frequency
    ranked = sorted(idx, key=lambda i: float(z_mag[i]), reverse=True)[:top_k]
    ranked.sort()

    peaks: List[ImpedancePeak] = []
    for i in ranked:
        f_p = float(freqs_hz[i])
        mag_p = float(z_mag[i])
        db_p = float(z_db[i])
        half_power = mag_p / math.sqrt(2.0)

        # Interpolate left -3 dB crossing
        left = i
        while left > 0 and z_mag[left] > half_power:
            left -= 1
        if left < i and z_mag[left + 1] != z_mag[left]:
            frac = (half_power - z_mag[left]) / (z_mag[left + 1] - z_mag[left])
            f_lo = float(freqs_hz[left] + frac * (freqs_hz[left + 1] - freqs_hz[left]))
        else:
            f_lo = float(freqs_hz[left])

        # Interpolate right -3 dB crossing
        right = i
        n = len(freqs_hz) - 1
        while right < n and z_mag[right] > half_power:
            right += 1
        if right > i and z_mag[right] != z_mag[right - 1]:
            frac = (half_power - z_mag[right - 1]) / (z_mag[right] - z_mag[right - 1])
            f_hi = float(freqs_hz[right - 1] + frac * (freqs_hz[right] - freqs_hz[right - 1]))
        else:
            f_hi = float(freqs_hz[right])

        bw = max(f_hi - f_lo, df)
        q_factor = f_p / bw
        peaks.append(
            ImpedancePeak(
                f_hz=round(f_p, 2),
                z_mag_ohm=round(mag_p, 2),
                z_db=round(db_p, 2),
                q_factor=round(q_factor, 2),
            )
        )
    return peaks


def analyze_harmonicity(
    peaks: Sequence[ImpedancePeak],
    expected_series: str,
    expected_fundamental_hz: Optional[float] = None,
) -> HarmonicityReport:
    """Measure peak frequency ratios against ideal ``1:3:5:7`` or ``1:2:3:4`` series."""
    if not peaks:
        return HarmonicityReport(expected_series, 0.0, [], [], 100.0, 100.0)

    peak_freqs = sorted(p.f_hz for p in peaks)
    # Pick the lowest peak near the instrument's nominal fundamental (skipping tiny artifacts)
    if expected_fundamental_hz is not None:
        f1 = min(peak_freqs, key=lambda f: abs(f - expected_fundamental_hz))
    else:
        f1 = peak_freqs[0]

    targets = [1, 3, 5, 7] if expected_series == "odd" else [1, 2, 3, 4]
    matched_ratios: List[float] = []
    rel_errs: List[float] = []

    for n in targets:
        target_f = n * f1
        best_f = min(peak_freqs, key=lambda f: abs(f - target_f))
        ratio = best_f / f1
        err_pct = 100.0 * abs(ratio - n) / n
        matched_ratios.append(round(ratio, 4))
        rel_errs.append(err_pct)

    return HarmonicityReport(
        expected_series=expected_series,
        fundamental_hz=round(f1, 2),
        ratios=matched_ratios,
        target_ratios=targets,
        max_rel_error_pct=round(max(rel_errs), 2),
        mean_rel_error_pct=round(sum(rel_errs) / len(rel_errs), 2),
    )


def probe_bore(
    bore: InstrumentBore,
    freq_min_hz: float = 50.0,
    freq_max_hz: float = 3500.0,
    n_freqs: int = 3451,
    temp_c: float = DEFAULT_TEMP_C,
    top_k: int = 8,
) -> BoreProbeResult:
    """Run full visco-thermal TMM impedance probe on a single ``InstrumentBore``."""
    freqs = np.linspace(freq_min_hz, freq_max_hz, n_freqs, dtype=np.float64)
    c0, rho, _ = air_constants(temp_c)
    z0_input = rho * c0 / (math.pi * bore.input_radius * bore.input_radius)

    z_in = compute_input_impedance(bore, freqs, temp_c=temp_c)
    has_bad = bool(not np.all(np.isfinite(z_in)))
    re_z = np.real(z_in)
    min_re_z = float(np.min(re_z)) if not has_bad else float("nan")
    # Allow tiny float64 rounding tolerance near 0 only
    passive = (not has_bad) and (min_re_z >= -1e-6 * z0_input)

    peaks = extract_top_peaks(freqs, z_in, z0_input, top_k=top_k)
    harm = analyze_harmonicity(peaks, bore.expected_series, bore.expected_fundamental_hz)
    f_cutoff = estimate_radiation_cutoff_hz(freqs, z_in, z0_input, peaks)
    f_horn = webster_horn_cutoff_hz(bore, temp_c=temp_c)
    ow_info = detect_openwind_backend()

    return BoreProbeResult(
        instrument=bore.name,
        family=bore.family,
        backend="cleanroom_tmm_zwikker_kosten",
        openwind_available=bool(ow_info["available"]),
        total_length_m=round(bore.total_length, 4),
        input_radius_m=round(bore.input_radius, 5),
        bell_radius_m=round(bore.bell_radius, 5),
        z0_input_ohm=round(z0_input, 2),
        radiation=bore.radiation,
        freq_min_hz=freq_min_hz,
        freq_max_hz=freq_max_hz,
        n_freqs=n_freqs,
        passive=passive,
        min_re_z_ohm=round(min_re_z, 4) if math.isfinite(min_re_z) else min_re_z,
        has_nan_or_inf=has_bad,
        f_cutoff_hz=round(f_cutoff, 2),
        f_horn_cutoff_hz=round(f_horn, 2),
        top_peaks=peaks,
        harmonicity=harm,
        notes=bore.description,
        extra={"openwind_version": ow_info["version"], "temp_c": temp_c},
    )


def _format_summary_line(res: BoreProbeResult) -> str:
    p_str = ", ".join(f"{p.f_hz:.0f}Hz({p.z_db:+.1f}dB,Q={p.q_factor:.1f})" for p in res.top_peaks[:4])
    return (
        f"{res.instrument:14s} | L={res.total_length_m:.3f}m "
        f"| f_cut={res.f_cutoff_hz:6.0f}Hz (horn {res.f_horn_cutoff_hz:6.0f}Hz) "
        f"| {res.harmonicity.expected_series:3s} err={res.harmonicity.max_rel_error_pct:4.1f}% "
        f"| passive={str(res.passive):5s} | {p_str}"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline Visco-Thermal Bore-Impedance & OpenWInD Benchmark Probe"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="Probe all 5 canonical wind instruments")
    group.add_argument(
        "--instrument",
        choices=sorted(CANONICAL_BORES.keys()),
        help="Probe a single canonical instrument bore",
    )
    parser.add_argument("--freq-min", type=float, default=50.0)
    parser.add_argument("--freq-max", type=float, default=3500.0)
    parser.add_argument("--n-freqs", type=int, default=3451)
    parser.add_argument("--temp-c", type=float, default=DEFAULT_TEMP_C)
    parser.add_argument("--out-json", type=Path, default=None, help="Write JSON report to path")
    args = parser.parse_args(argv)

    names = list(CANONICAL_BORES.keys()) if args.all else [args.instrument]
    results = [
        probe_bore(
            CANONICAL_BORES[name],
            freq_min_hz=args.freq_min,
            freq_max_hz=args.freq_max,
            n_freqs=args.n_freqs,
            temp_c=args.temp_c,
        )
        for name in names
    ]

    for res in results:
        print(_format_summary_line(res))

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "probe": "openwind_visco_thermal_tmm",
            "temp_c": args.temp_c,
            "openwind_backend": detect_openwind_backend(),
            "results": {r.instrument: r.to_dict() for r in results},
        }
        args.out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
