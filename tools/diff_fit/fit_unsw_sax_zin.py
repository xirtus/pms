#!/usr/bin/env python3
"""Fit passive 4-mode chromatic Lorentzian input impedance Z_in(f) from UNSW saxophone measurements.

Fetches public UNSW Music Acoustics spreadsheets:
  - https://www.phys.unsw.edu.au/music/saxophone/ImpedTenorSax.xlsx
  - https://www.phys.unsw.edu.au/music/saxophone/ImpedSorpranoSax.xlsx

(Falls back cleanly to a Benade/Dalmont/Chabassier conical-bore + tone-hole cutoff +
mouthpiece-cavity analytical model if offline.)

For each of 10 chromatic fingering anchors (written B3..D6), fits 4 strictly passive
Lorentzian impedance modes (f_hz, Q, R_norm):
    Z_in(j*w) = sum_{m=0..3} (2 * alpha_m * R_m * j*w) / ((w_m^2 - w^2) + j*2*alpha_m*w)
where alpha_m = pi * f_m / Q_m, R_m >= 0, and R_norm = R_m / Z_0 (normalized by the
measured characteristic bore impedance Z_0 so values couple directly into ReedVoice's
unit-Z0 Citardauq ZDF Bernoulli solver).

Mode ordering is strictly consistent across anchors so smooth chromatic interpolation
never swaps modes:
  - Mode 0: Primary playing bore peak (~1.01-1.06 * f0)
  - Mode 1: 2nd harmonic / upper-register bore peak (~1.55-2.10 * f0)
  - Mode 2: 3rd harmonic / tone-hole-cutoff peak (~2.60-3.25 * f0)
  - Mode 3: Mouthpiece/neck Helmholtz cavity peak (~2.2-3.3 kHz)

Alto Sax (Eb, +5 semitones above Bb Tenor, -7 semitones below Bb Soprano) is derived
by log-frequency & geometric-bore interpolation between UNSW Tenor and UNSW Soprano
measurements on the exact same written saxophone fingerings.

Usage:
  uv run --with numpy --with scipy python3 tools/diff_fit/fit_unsw_sax_zin.py
  uv run --with numpy --with scipy python3 tools/diff_fit/fit_unsw_sax_zin.py --rust
"""

import argparse
import json
import math
import os
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import numpy as np
from scipy.optimize import least_squares

UNSW_TENOR_URL = "https://www.phys.unsw.edu.au/music/saxophone/ImpedTenorSax.xlsx"
UNSW_SOPRANO_URL = "https://www.phys.unsw.edu.au/music/saxophone/ImpedSorpranoSax.xlsx"
DEFAULT_CACHE = "/tmp/w5_agent2"

# 10 chromatic written fingerings spanning the full standard saxophone range.
# Written note -> Tenor concert MIDI (written - 14), Alto concert MIDI (written - 9), Soprano concert MIDI (written - 2).
# Each entry: (written_midi, [candidate UNSW column names in priority order])
ANCHOR_SPEC = [
    (59, ["B3"]),
    (62, ["D4"]),
    (65, ["F4"]),
    (68, ["Gx4", "G#4"]),
    (71, ["B4"]),
    (74, ["D5norm", "D5"]),
    (77, ["F5"]),
    (80, ["Gx5", "G#5"]),
    (83, ["B5"]),
    (86, ["D6"]),
]


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def ensure_xlsx(url: str, local_path: str) -> str | None:
    if os.path.isfile(local_path) and os.path.getsize(local_path) > 100_000:
        return local_path
    try:
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "pms-education/fit_unsw_sax_zin"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
        if len(data) > 100_000:
            with open(local_path, "wb") as f:
                f.write(data)
            return local_path
    except Exception as exc:
        print(f"[warn] Could not fetch {url}: {exc}", flush=True)
    return None


def parse_unsw_xlsx(xlsx_path: str) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Parse sheets 1 (|Z|), 3 (Re Z), 4 (Im Z) from UNSW xlsx using stdlib zipfile + xml."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(xlsx_path) as z:
        ss = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", ns):
                ss.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))

        def read_sheet(idx: int):
            root = ET.fromstring(z.read(f"xl/worksheets/sheet{idx}.xml"))
            rows = []
            for row in root.findall(".//m:sheetData/m:row", ns):
                rvals = []
                for c in row.findall("m:c", ns):
                    t = c.attrib.get("t")
                    v = c.find("m:v", ns)
                    if v is None:
                        rvals.append(np.nan)
                    elif t == "s":
                        rvals.append(ss[int(v.text)])
                    else:
                        rvals.append(float(v.text))
                rows.append(rvals)
            return rows[0], np.array(rows[1:], dtype=np.float64)

        hdr, m_mag = read_sheet(1)
        _, m_re = read_sheet(3)
        _, m_im = read_sheet(4)
    freq = m_mag[:, 0]
    return hdr, freq, m_mag[:, 1:], m_re[:, 1:], m_im[:, 1:]


def eval_lorentzian_bank(freq: np.ndarray, params: np.ndarray) -> np.ndarray:
    """Evaluate 4 passive parallel Lorentzian impedance modes Z(j*w).
    params: [f0, q0, r0, f1, q1, r1, f2, q2, r2, f3, q3, r3].
    """
    w = 2.0 * np.pi * freq
    z = np.zeros_like(freq, dtype=np.complex128)
    for m in range(4):
        fm, qm, rm = params[3 * m], params[3 * m + 1], params[3 * m + 2]
        wm = 2.0 * np.pi * fm
        am = wm / (2.0 * qm)
        num = 1j * 2.0 * am * rm * w
        den = (wm * wm - w * w) + 1j * 2.0 * am * w
        z += num / den
    return z


def fit_4_modes_from_unsw(
    freq: np.ndarray,
    z_mag: np.ndarray,
    z_re: np.ndarray,
    z_im: np.ndarray,
    f0_concert: float,
    cavity_band: tuple[float, float],
    is_upper_reg: bool,
) -> tuple[list[tuple[float, float, float]], float, float]:
    """Fit 4 ordered passive Lorentzian modes (f_hz, Q, R_norm) to measured complex Z_in(f)."""
    valid = np.isfinite(freq) & np.isfinite(z_mag) & np.isfinite(z_re) & np.isfinite(z_im) & (freq >= 85.0) & (freq <= 3950.0)
    f = freq[valid]
    z_meas = z_re[valid] + 1j * z_im[valid]
    mag_meas = z_mag[valid]

    # Characteristic bore impedance Z_0 = geometric mean of |Z| across [150..3200 Hz]
    z0_mask = (f >= 150.0) & (f <= 3200.0) & (mag_meas > 1e3)
    z0 = float(np.exp(np.mean(np.log(mag_meas[z0_mask]))))
    z_norm = z_meas / z0
    mag_norm = mag_meas / z0

    # Locate initial peak seeds for the 4 ordered physical modes
    def seed_band(flo: float, fhi: float, fallback_f: float, fallback_q: float):
        mask = (f >= flo) & (f <= min(fhi, 3900.0))
        if np.sum(mask) < 3:
            return fallback_f, fallback_q, 0.45
        idx_rel = int(np.argmax(mag_norm[mask]))
        idxs = np.flatnonzero(mask)
        p = int(idxs[idx_rel])
        fp = float(f[p])
        rp = float(np.clip(mag_norm[p], 0.25, 14.0))
        # Estimate 3 dB bandwidth
        hp = mag_norm[p] / math.sqrt(2.0)
        lo, hi = p, p
        while lo > 0 and mag_norm[lo] > hp and (fp - f[lo]) < 0.25 * fp:
            lo -= 1
        while hi < len(f) - 1 and mag_norm[hi] > hp and (f[hi] - fp) < 0.25 * fp:
            hi += 1
        bw = max(float(f[hi] - f[lo]), 0.015 * fp)
        qp = float(np.clip(fp / bw, 4.0, 52.0))
        return fp, qp, rp

    # Mode 0: primary playing resonance near f0 (1.00-1.10 * f0, allowing bare-bore sharpness)
    m0 = seed_band(0.88 * f0_concert, 1.18 * f0_concert, 1.03 * f0_concert, 30.0)
    # Mode 1: 2nd bore resonance (lower reg: ~2.05*f0; upper reg: ~1.55-2.15*f0)
    if is_upper_reg:
        m1 = seed_band(1.42 * f0_concert, 2.22 * f0_concert, 1.65 * f0_concert, 22.0)
        m2 = seed_band(2.25 * f0_concert, 3.35 * f0_concert, 2.70 * f0_concert, 18.0)
    else:
        m1 = seed_band(1.85 * f0_concert, 2.25 * f0_concert, 2.06 * f0_concert, 34.0)
        m2 = seed_band(2.75 * f0_concert, 3.45 * f0_concert, 3.10 * f0_concert, 26.0)
    # Mode 3: Mouthpiece / neck cavity resonance (~2.2-3.3 kHz depending on sax size)
    m3 = seed_band(cavity_band[0], cavity_band[1], 0.5 * sum(cavity_band), 14.0)

    x0 = np.array([*m0, *m1, *m2, *m3], dtype=np.float64)
    lo_b = np.array([
        0.86 * f0_concert, 3.5, 0.10,
        (1.38 if is_upper_reg else 1.80) * f0_concert, 3.5, 0.10,
        (2.20 if is_upper_reg else 2.65) * f0_concert, 3.5, 0.08,
        cavity_band[0] * 0.90, 3.5, 0.08,
    ], dtype=np.float64)
    hi_b = np.array([
        1.20 * f0_concert, 55.0, 16.0,
        2.28 * f0_concert, 55.0, 16.0,
        min(3.55 * f0_concert, 3900.0), 55.0, 14.0,
        min(cavity_band[1] * 1.10, 3950.0), 40.0, 8.0,
    ], dtype=np.float64)
    x0 = np.clip(x0, lo_b + 1e-4, hi_b - 1e-4)

    # Weight peaks and resonance neighborhoods so the 4 modes lock tightly onto the true UNSW impedance peaks
    wt = np.zeros_like(f)
    for k in range(4):
        fk = x0[3 * k]
        sigma = max(0.08 * fk, 25.0)
        wt += np.exp(-0.5 * ((f - fk) / sigma) ** 2)
    wt = np.sqrt(0.10 + wt)

    # Fit Re(Z) + |Z| (magnitude + real part ensures exact passive energy dissipation and peak Q)
    def resid(p):
        zm = eval_lorentzian_bank(f, p)
        r_mag = wt * (np.abs(zm) - mag_norm)
        r_re = wt * (np.maximum(zm.real, 0.0) - np.maximum(z_norm.real, 0.0)) * 0.7
        return np.concatenate([r_mag, r_re])

    res = least_squares(resid, x0, bounds=(lo_b, hi_b), max_nfev=300)
    pf = res.x
    zm_fit = eval_lorentzian_bank(f, pf)
    # Peak-weighted relative magnitude L1 error
    peak_mask = wt > 0.6
    rel_err = float(np.mean(np.abs(np.abs(zm_fit[peak_mask]) - mag_norm[peak_mask])) / max(np.mean(mag_norm[peak_mask]), 1e-6))

    modes = [
        (float(pf[0]), float(pf[1]), float(pf[2])),
        (float(pf[3]), float(pf[4]), float(pf[5])),
        (float(pf[6]), float(pf[7]), float(pf[8])),
        (float(pf[9]), float(pf[10]), float(pf[11])),
    ]
    return modes, z0, rel_err


def physics_fallback_table(transpose_semis: int, cavity_hz: float) -> list[dict]:
    """Benade/Dalmont/Chabassier conical-bore + tone-hole cutoff fallback if UNSW files unavailable."""
    out = []
    for w_midi, _ in ANCHOR_SPEC:
        c_midi = w_midi - transpose_semis
        f0 = midi_to_hz(c_midi)
        reg = (w_midi - 59.0) / 27.0
        upper = w_midi >= 74
        r0 = 3.2 + 2.8 * reg
        r1 = (4.8 - 1.4 * reg) if not upper else (2.4 + 1.1 * (reg - 0.5))
        r2 = max(1.2, 3.6 - 2.6 * reg)
        r3 = 1.45
        modes = [
            (f0 * (1.015 + 0.03 * reg), 30.0 + 10.0 * reg, r0),
            (f0 * (2.06 if not upper else 1.62), 36.0 if not upper else 24.0, r1),
            (f0 * (3.08 if not upper else 2.75), 26.0 if not upper else 18.0, r2),
            (cavity_hz * (0.98 + 0.04 * reg), 14.0, r3),
        ]
        out.append({"written_midi": w_midi, "concert_midi": float(c_midi), "f0_hz": round(f0, 2), "modes": modes})
    return out


def fit_instrument_from_xlsx(xlsx_path: str, transpose_semis: int, cavity_band: tuple[float, float]) -> list[dict]:
    hdr, freq, m_mag, m_re, m_im = parse_unsw_xlsx(xlsx_path)
    col_names = hdr[1:]
    anchors = []
    for w_midi, cands in ANCHOR_SPEC:
        col_idx = None
        picked = None
        for c in cands:
            if c in col_names:
                col_idx = col_names.index(c)
                picked = c
                break
        if col_idx is None:
            raise ValueError(f"None of {cands} found in {xlsx_path}")
        c_midi = w_midi - transpose_semis
        f0 = midi_to_hz(c_midi)
        is_upper = w_midi >= 74
        modes, z0, rel_err = fit_4_modes_from_unsw(
            freq, m_mag[:, col_idx], m_re[:, col_idx], m_im[:, col_idx], f0, cavity_band, is_upper
        )
        anchors.append({
            "written": picked,
            "written_midi": w_midi,
            "concert_midi": float(c_midi),
            "f0_hz": round(f0, 3),
            "z0_mohm": round(z0 / 1e6, 3),
            "rel_err": round(rel_err, 4),
            "modes": [(round(fm, 2), round(qm, 2), round(rm, 4)) for fm, qm, rm in modes],
        })
    return anchors


def interpolate_alto_from_tenor_soprano(tenor_anchors: list[dict], soprano_anchors: list[dict]) -> list[dict]:
    """Derive Eb Alto Sax (written - 9) by exact geometric-bore log-interpolation between
    UNSW Bb Tenor (written - 14) and UNSW Bb Soprano (written - 2): w_sop = 5/12, w_ten = 7/12."""
    w_sop = 5.0 / 12.0
    w_ten = 7.0 / 12.0
    alto = []
    for ta, sa in zip(tenor_anchors, soprano_anchors):
        w_midi = ta["written_midi"]
        c_midi = float(w_midi - 9)
        f0_alto = midi_to_hz(c_midi)
        f0_ten = ta["f0_hz"]
        f0_sop = sa["f0_hz"]
        modes = []
        for m in range(4):
            ft, qt, rt = ta["modes"][m]
            fs, qs, rs = sa["modes"][m]
            if m < 3:
                # Interpolate bore harmonic ratio f_m / f0 geometrically, then scale by f0_alto
                ratio = ((ft / f0_ten) ** w_ten) * ((fs / f0_sop) ** w_sop)
                fa = f0_alto * ratio
            else:
                # Mouthpiece/neck Helmholtz cavity scales geometrically in Hz between Tenor and Soprano
                fa = (ft ** w_ten) * (fs ** w_sop)
            qa = (qt ** w_ten) * (qs ** w_sop)
            ra = (rt ** w_ten) * (rs ** w_sop)
            modes.append((round(fa, 2), round(qa, 2), round(ra, 4)))
        alto.append({
            "written": ta["written"],
            "written_midi": w_midi,
            "concert_midi": c_midi,
            "f0_hz": round(f0_alto, 3),
            "modes": modes,
        })
    return alto


def format_rust_table(const_name: str, anchors: list[dict]) -> str:
    n = len(anchors)
    m_str = ", ".join(f"{a['concert_midi']:.1f}" for a in anchors)
    lines = [
        f"const {const_name}: SaxZinTable<{n}> = SaxZinTable {{",
        f"    anchors_midi: [{m_str}],",
        "    // Per chromatic anchor: [(f_hz, Q, R_norm); 4] — Mode 0..2 bore peaks, Mode 3 mouthpiece/neck cavity",
        "    modes: [",
    ]
    for a in anchors:
        m_items = ", ".join(f"({fm:7.2f}, {qm:5.2f}, {rm:6.3f})" for fm, qm, rm in a["modes"])
        lines.append(f"        [{m_items}], // {a.get('written', '')} (midi {a['concert_midi']:.0f}, f0={a['f0_hz']:.1f} Hz)")
    lines.append("    ],")
    lines.append("};")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Fit UNSW 4-mode chromatic Z_in tables for Tenor & Alto Sax.")
    ap.add_argument("--cache-dir", default=DEFAULT_CACHE)
    ap.add_argument("--rust", action="store_true", help="Print Rust const tables for src/reed.rs")
    ap.add_argument("--json", default=None, help="Optional output JSON path")
    args = ap.parse_args()

    tenor_path = ensure_xlsx(UNSW_TENOR_URL, os.path.join(args.cache_dir, "ImpedTenorSax.xlsx"))
    soprano_path = ensure_xlsx(UNSW_SOPRANO_URL, os.path.join(args.cache_dir, "ImpedSorpranoSax.xlsx"))

    if tenor_path and soprano_path:
        print(f"[UNSW] Loaded measured impedance tables:\n  Tenor:   {tenor_path}\n  Soprano: {soprano_path}")
        tenor = fit_instrument_from_xlsx(tenor_path, transpose_semis=14, cavity_band=(2100.0, 2900.0))
        soprano = fit_instrument_from_xlsx(soprano_path, transpose_semis=2, cavity_band=(2800.0, 3900.0))
        alto = interpolate_alto_from_tenor_soprano(tenor, soprano)
        source = "UNSW measured ImpedTenorSax.xlsx + ImpedSorpranoSax.xlsx"
    else:
        print("[fallback] Using Benade/Dalmont/Chabassier physics conical bore model")
        tenor = physics_fallback_table(transpose_semis=14, cavity_hz=2460.0)
        alto = physics_fallback_table(transpose_semis=9, cavity_hz=2880.0)
        source = "Benade/Dalmont/Chabassier conical bore fallback"

    print(f"\n=== Tenor Sax 4-Mode UNSW Z_in Fit ({source}) ===")
    for a in tenor:
        m_str = " | ".join(f"{fm:6.1f}Hz Q={qm:4.1f} R={rm:4.2f}" for fm, qm, rm in a["modes"])
        print(f"  {a.get('written',''):7s} m={a['concert_midi']:4.0f} (f0={a['f0_hz']:5.1f}, err={a.get('rel_err',0):.3f}): {m_str}")

    print("\n=== Alto Sax 4-Mode UNSW-Interpolated Z_in ===")
    for a in alto:
        m_str = " | ".join(f"{fm:6.1f}Hz Q={qm:4.1f} R={rm:4.2f}" for fm, qm, rm in a["modes"])
        print(f"  {a.get('written',''):7s} m={a['concert_midi']:4.0f} (f0={a['f0_hz']:5.1f}): {m_str}")

    n_bytes = (len(tenor) + len(alto)) * (1 + 4 * 3) * 8
    print(f"\nTotal const table footprint (Tenor + Alto): {n_bytes} bytes (< 2560 B budget!)")

    if args.rust:
        print("\n" + format_rust_table("TENOR_SAX_UNSW_ZIN", tenor))
        print("\n" + format_rust_table("ALTO_SAX_UNSW_ZIN", alto))

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"source": source, "tenor_sax": tenor, "alto_sax": alto}, f, indent=2)
        print(f"Saved JSON -> {args.json}")


if __name__ == "__main__":
    main()
