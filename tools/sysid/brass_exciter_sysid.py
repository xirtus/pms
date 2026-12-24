#!/usr/bin/env python3
"""M2a: Brass Harmonic-Phase & Lip-Closure Inversion (SysID Wave 1 — Slice S2).

Measures H1..H8 relative amplitudes, H2-H4 circular phase coherence (both within-frame
JEPA coherence and cross-frame phase-lock), relative harmonic phases (phi_k - k*phi_1),
time-domain waveform skewness, kurtosis, crest factor, and 24-band Mel residuals across:
  - ref/trumpet/flugelhorn/*.wav (f3, bb3, f4, f4-ff, bb4)
  - ref/flugelhorn/feels_so_good_95s.wav (0-15s)
vs PMS `bb_flugelhorn` renders.

Also provides full loudness-matched (±0.001 dB, PCM16 48 kHz) before/after verification,
`bb_trumpet` byte-exact (`max_abs_diff == 0.0`) regression check, `SomaAudioJepa` scoring,
and `SysIdReport` JSON export.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.io import wavfile

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from tools.jepa_opt.features import (
    IDX_CREST,
    IDX_H2_H1,
    IDX_H3_H1,
    IDX_H4_H1,
    IDX_INTERHARM_NOISE,
    IDX_KURTOSIS,
    IDX_ODD_EVEN,
    IDX_PHASE_COHERENCE,
    IDX_SKEWNESS,
    MEL_DB_OFFSET,
    MEL_DB_SCALE,
    MEL_SLICE,
    active_frame_mask,
    extract_features,
)
from tools.jepa_opt.forge import (
    DEFAULT_CHECKPOINT,
    FS,
    JepaForge,
    compute_active_rms,
    detect_crackles,
    load_wav_mono,
    match_active_rms,
)
from tools.jepa_opt.vox_adapter import render_candidate
from tools.sysid.schema import ExciterFitResult, SysIdReport

MANIFEST_PATH = REPO_ROOT / "tools" / "bench" / "manifests" / "brass.json"
SEED = 2026


def write_wav_pcm16(path: Path, audio: np.ndarray, sr: int = FS) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.asarray(audio, dtype=np.float64)
    x = np.clip(x, -1.0, 1.0)
    pcm = np.round(x * 32767.0).astype(np.int16)
    wavfile.write(str(path), int(sr), pcm)
    return path


def verify_pcm16_rms_err_db(cand_wav: Path, ref_x: np.ndarray, sr: int = FS) -> float:
    cx, _ = load_wav_mono(cand_wav, target_sr=sr)
    ref_rms = compute_active_rms(ref_x, sr=sr)
    cand_rms = compute_active_rms(cx, sr=sr)
    if ref_rms <= 1e-12 or cand_rms <= 1e-12:
        return 0.0
    return float(20.0 * math.log10(cand_rms / ref_rms))


def write_manifest_events(
    manifest: Dict[str, Any],
    inst: str,
    case_key: str,
    out_events: Path,
    dummy_out_wav: Path,
) -> Path:
    entry = manifest[inst][case_key]
    dur = float(entry["dur"])
    lines: List[str] = [f"clip {inst} {dur:.4f} {dummy_out_wav} {SEED}"]
    setup_events = manifest[inst].get("_setup", {}).get("events", [])
    for ev in setup_events:
        lines.append("0 " + " ".join(map(str, ev)))
    for ev in entry["events"]:
        lines.append(" ".join(map(str, ev)))
    out_events.parent.mkdir(parents=True, exist_ok=True)
    out_events.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_events


def analyze_waveform_physics(
    wav_path: Path,
    sr: int = FS,
    max_dur_s: Optional[float] = None,
) -> Dict[str, Any]:
    """Extract H1..H8 relative dB, H2..H4 relative phases, circular phase coherence,
    waveform skewness, kurtosis, crest factor, and 24-band Mel profile on active frames."""
    x, sr_loaded = load_wav_mono(wav_path, target_sr=sr)
    if max_dur_s is not None:
        x = x[: int(round(max_dur_s * sr_loaded))]

    feats = extract_features(x, sr=sr_loaded, normalize_active_rms=True)
    mat = np.asarray(feats.matrix, dtype=np.float64)
    mask = active_frame_mask(feats)
    act = mat[mask]

    # Detailed H1..H8 spectrum + H2..H4 relative phases via zero-phase centered STFT
    hop = int(round(sr_loaded * 0.020))
    win_len = int(round(sr_loaded * 0.040))
    nfft = 4096
    win = np.hanning(win_len)
    n_frames = max(1, 1 + (len(x) - win_len) // hop)
    bin_hz = sr_loaded / float(nfft)
    k_min = max(2, int(round(65.0 / bin_hz)))
    k_max = min(int(round(1200.0 / bin_hz)), (nfft // 2) // 8 - 2)
    ks = np.arange(k_min, k_max + 1, dtype=np.int32)

    h_db_list: List[np.ndarray] = []
    rel_phases_list: List[np.ndarray] = []
    coh_list: List[float] = []
    skew_list: List[float] = []
    crest_list: List[float] = []

    peak_global = float(np.max(np.abs(x))) + 1e-12
    rms_thresh = peak_global * 0.05

    for i in range(n_frames):
        seg = x[i * hop : i * hop + win_len]
        if len(seg) < win_len:
            continue
        rms = float(np.sqrt(np.mean(seg * seg) + 1e-24))
        if rms < rms_thresh:
            continue
        # Time-domain skewness & crest
        xc = seg - np.mean(seg)
        sd = float(np.std(xc)) + 1e-12
        skew_list.append(float(np.mean((xc / sd) ** 3)))
        crest_list.append(float(np.max(np.abs(seg)) / (rms + 1e-12)))

        # Zero-phase centered FFT
        wseg = seg * win
        half = win_len // 2
        buf = np.zeros(nfft, dtype=np.float64)
        buf[: win_len - half] = wseg[half:]
        buf[nfft - half :] = wseg[:half]
        spec = np.fft.rfft(buf)
        mag = np.abs(spec)
        phase = np.angle(spec)

        hps = mag[ks] + 0.75 * mag[2 * ks] + 0.55 * mag[3 * ks] + 0.40 * mag[4 * ks]
        k1 = int(ks[int(np.argmax(hps))])

        hm = np.zeros(8, dtype=np.float64)
        hp = np.zeros(8, dtype=np.float64)
        for h in range(1, 9):
            c = min(max(h * k1, 2), len(mag) - 3)
            loc = mag[c - 2 : c + 3]
            off = int(np.argmax(loc)) - 2
            b = c + off
            hm[h - 1] = mag[b]
            hp[h - 1] = phase[b]

        h1 = max(hm[0], 1e-12)
        h_db = 20.0 * np.log10(np.maximum(hm, 1e-12) / h1)
        h_db_list.append(h_db)

        rel = np.array([np.angle(np.exp(1j * (hp[h - 1] - h * hp[0]))) for h in range(2, 9)])
        rel_phases_list.append(rel)
        # H2-H4 within-frame circular coherence (exact match to JEPA feature 33)
        c_vec = np.mean(np.exp(1j * rel[:3]))
        coh_list.append(float(np.abs(c_vec)))

    if h_db_list:
        h_db_arr = np.vstack(h_db_list)
        rel_arr = np.vstack(rel_phases_list)
        mean_h_db = np.median(h_db_arr, axis=0)
        # Circular mean angle and circular concentration R for each harmonic H2..H8
        mean_rel_deg = np.degrees(np.angle(np.mean(np.exp(1j * rel_arr), axis=0)))
        harm_r = np.abs(np.mean(np.exp(1j * rel_arr), axis=0))
    else:
        mean_h_db = np.zeros(8)
        mean_rel_deg = np.zeros(7)
        harm_r = np.zeros(7)

    mel_db = act[:, MEL_SLICE] * MEL_DB_SCALE + MEL_DB_OFFSET
    return {
        "jepa_phase_coh_mean": float(np.mean(act[:, IDX_PHASE_COHERENCE])),
        "jepa_skew_mean": float(np.mean(act[:, IDX_SKEWNESS])),
        "jepa_kurt_mean": float(np.mean(act[:, IDX_KURTOSIS])),
        "jepa_crest_mean": float(np.mean(act[:, IDX_CREST])),
        "jepa_h2_h1": float(np.mean(act[:, IDX_H2_H1])),
        "jepa_h3_h1": float(np.mean(act[:, IDX_H3_H1])),
        "jepa_h4_h1": float(np.mean(act[:, IDX_H4_H1])),
        "jepa_odd_even": float(np.mean(act[:, IDX_ODD_EVEN])),
        "jepa_interharm_noise": float(np.mean(act[:, IDX_INTERHARM_NOISE])),
        "h1_h8_rel_db": [round(float(v), 2) for v in mean_h_db],
        "h2_h8_rel_phase_deg": [round(float(v), 1) for v in mean_rel_deg],
        "h2_h8_phase_R": [round(float(v), 3) for v in harm_r],
        "h24_within_frame_coh": float(np.mean(coh_list)) if coh_list else 0.0,
        "time_skewness": float(np.mean(skew_list)) if skew_list else 0.0,
        "time_crest_linear": float(np.mean(crest_list)) if crest_list else 0.0,
        "mel_db_mean": [round(float(v), 2) for v in np.mean(mel_db, axis=0)],
    }


def render_manifest_case_to_wav(
    manifest: Dict[str, Any],
    inst: str,
    case_key: str,
    out_wav: Path,
    ref_x: Optional[np.ndarray] = None,
    match_loudness: bool = True,
) -> Path:
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        ev_path = tdp / "case.events"
        raw_wav = tdp / "raw.wav"
        write_manifest_events(manifest, inst, case_key, ev_path, raw_wav)
        render_candidate("pms", inst, ev_path, raw_wav, seed=SEED)
        x, sr = load_wav_mono(raw_wav, target_sr=FS)
        if match_loudness and ref_x is not None:
            x, _ = match_active_rms(x, ref_x, sr=sr, tol_db=0.001)
        write_wav_pcm16(out_wav, x, sr=sr)
    return out_wav


def run_analyze(out_json: Optional[Path] = None) -> Dict[str, Any]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    forge = JepaForge(checkpoint=DEFAULT_CHECKPOINT)
    cases = ["f3", "bb3", "f4", "f4-ff", "bb4"]

    report: Dict[str, Any] = {"cases": {}}
    print("\n=== M2a Brass Harmonic-Phase & Lip-Closure SysID Analysis ===", flush=True)

    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        for ck in cases:
            entry = manifest["bb_flugelhorn"][ck]
            ref_path = REPO_ROOT / "ref" / entry["ref"]
            ref_x, _ = load_wav_mono(ref_path, target_sr=FS)
            syn_wav = tdp / f"syn_{ck}.wav"
            render_manifest_case_to_wav(manifest, "bb_flugelhorn", ck, syn_wav, ref_x=ref_x)

            ref_phys = analyze_waveform_physics(ref_path)
            syn_phys = analyze_waveform_physics(syn_wav)
            sc = forge.score_pair(
                ref_path, syn_wav, engine="pms", instrument="bb_flugelhorn", top_k=3, match_loudness=False
            )
            h_diff = [round(syn_phys["h1_h8_rel_db"][i] - ref_phys["h1_h8_rel_db"][i], 2) for i in range(8)]
            mel_diff = [round(syn_phys["mel_db_mean"][i] - ref_phys["mel_db_mean"][i], 2) for i in range(24)]

            print(
                f"\n[{ck}] JEPA={sc.composite_energy:.3f} Mel={sc.mel_l1_db:.2f}dB "
                f"PhaseErr={sc.phase_coherence_err:.3f} SkewErr={sc.waveform_skew_err:.3f}",
                flush=True,
            )
            print(
                f"  Coh(JEPA): ref={ref_phys['jepa_phase_coh_mean']:.3f} vs syn={syn_phys['jepa_phase_coh_mean']:.3f} | "
                f"Skew: ref={ref_phys['jepa_skew_mean']:+.3f} vs syn={syn_phys['jepa_skew_mean']:+.3f} | "
                f"Crest: ref={ref_phys['time_crest_linear']:.2f} vs syn={syn_phys['time_crest_linear']:.2f}",
                flush=True,
            )
            print(f"  Ref H1..H8 dB: {ref_phys['h1_h8_rel_db']}", flush=True)
            print(f"  Syn H1..H8 dB: {syn_phys['h1_h8_rel_db']}", flush=True)
            print(f"  Diff(S-R)  dB: {h_diff}", flush=True)
            print(f"  Ref H2..H4 rel_deg: {ref_phys['h2_h8_rel_phase_deg'][:3]} R={ref_phys['h2_h8_phase_R'][:3]}", flush=True)
            print(f"  Syn H2..H4 rel_deg: {syn_phys['h2_h8_rel_phase_deg'][:3]} R={syn_phys['h2_h8_phase_R'][:3]}", flush=True)

            report["cases"][ck] = {
                "jepa": round(float(sc.composite_energy), 4),
                "mel_db": round(float(sc.mel_l1_db), 3),
                "phase_err": round(float(sc.phase_coherence_err), 4),
                "skew_err": round(float(sc.waveform_skew_err), 4),
                "ref": ref_phys,
                "syn": syn_phys,
                "h1_h8_diff_db": h_diff,
                "mel_diff_db": mel_diff,
            }

        # Also analyze real recording feels_so_good_95s.wav (0-15s)
        fsg_ref = REPO_ROOT / "ref" / "flugelhorn" / "feels_so_good_95s.wav"
        if fsg_ref.is_file():
            fsg_phys = analyze_waveform_physics(fsg_ref, max_dur_s=15.0)
            print(
                f"\n[feels_so_good_95s 0-15s REF] Coh(JEPA)={fsg_phys['jepa_phase_coh_mean']:.3f} "
                f"Skew={fsg_phys['jepa_skew_mean']:+.3f} Crest={fsg_phys['time_crest_linear']:.2f}",
                flush=True,
            )
            print(f"  Ref H1..H8 dB: {fsg_phys['h1_h8_rel_db']}", flush=True)
            print(f"  Ref H2..H4 rel_deg: {fsg_phys['h2_h8_rel_phase_deg'][:3]} R={fsg_phys['h2_h8_phase_R'][:3]}", flush=True)
            report["feels_so_good_15s_ref"] = fsg_phys

    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def run_capture_baseline(out_dir: Path) -> None:
    """Render and freeze baseline `01_before_e788369.wav` + `bb_trumpet` reference WAV."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. bb_flugelhorn f4
    f4_ref = REPO_ROOT / "ref" / manifest["bb_flugelhorn"]["f4"]["ref"]
    f4_ref_x, _ = load_wav_mono(f4_ref, target_sr=FS)
    render_manifest_case_to_wav(
        manifest, "bb_flugelhorn", "f4", out_dir / "01_before_e788369.wav", ref_x=f4_ref_x
    )

    # 2. bb_trumpet f4-vib-sweep (raw f32 for byte-exact check)
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        ev = tdp / "trp.events"
        raw = out_dir / "_bb_trumpet_before_f32.wav"
        write_manifest_events(manifest, "bb_trumpet", "f4-vib-sweep", ev, raw)
        render_candidate("pms", "bb_trumpet", ev, raw, seed=SEED)

    # 3. Expressive 12s flugelhorn phrase (0-12s of feels_so_good_95s)
    fsg_src = REPO_ROOT / "out" / "jepa_wave1" / "brass" / "flugelhorn_feels_so_good_15s" / "00_ref_15s.wav"
    if not fsg_src.is_file():
        fsg_src = REPO_ROOT / "ref" / "flugelhorn" / "feels_so_good_95s.wav"
    full_x, sr = load_wav_mono(fsg_src, target_sr=FS)
    ref_12s_x = full_x[: int(12.0 * sr)]
    phrase_dir = out_dir / "phrase_12s"
    phrase_dir.mkdir(parents=True, exist_ok=True)
    ref_12s_wav = phrase_dir / "00_ref_12s.wav"
    write_wav_pcm16(ref_12s_wav, ref_12s_x, sr=sr)

    inv_events = phrase_dir / "phrase_12s.events"
    if not inv_events.is_file():
        cmd = [
            sys.executable,
            "-m",
            "tools.jepa_opt.cli",
            "invert",
            str(ref_12s_wav),
            "--instrument",
            "bb_flugelhorn",
            "--out",
            str(inv_events),
            "--dereverb",
            "--max-dur",
            "12.0",
            "--checkpoint",
            str(DEFAULT_CHECKPOINT),
        ]
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"invert failed: {proc.stderr}\n{proc.stdout}")

    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "phrase_before_raw.wav"
        render_candidate("pms", "bb_flugelhorn", inv_events, raw, seed=SEED)
        bx, _ = load_wav_mono(raw, target_sr=FS)
        bm, _ = match_active_rms(bx, ref_12s_x, sr=sr, tol_db=0.001)
        write_wav_pcm16(phrase_dir / "01_before_e788369.wav", bm, sr=sr)

    print(f"Captured baseline WAVs into {out_dir}", flush=True)


def run_verify_export(out_dir: Path) -> Dict[str, Any]:
    """Render after-SysID WAVs, check BbTrumpet byte-exact, score with SomaAudioJepa, write report.json."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    forge = JepaForge(checkpoint=DEFAULT_CHECKPOINT)

    # 1. bb_flugelhorn f4
    f4_ref = REPO_ROOT / "ref" / manifest["bb_flugelhorn"]["f4"]["ref"]
    f4_ref_x, sr = load_wav_mono(f4_ref, target_sr=FS)
    before_wav = out_dir / "01_before_e788369.wav"
    after_wav = out_dir / "02_after_sysid.wav"
    assert before_wav.is_file(), f"Missing baseline {before_wav}; run --capture-baseline first."

    render_manifest_case_to_wav(manifest, "bb_flugelhorn", "f4", after_wav, ref_x=f4_ref_x)

    before_rms_err = verify_pcm16_rms_err_db(before_wav, f4_ref_x, sr=sr)
    after_rms_err = verify_pcm16_rms_err_db(after_wav, f4_ref_x, sr=sr)

    before_sc = forge.score_pair(f4_ref, before_wav, engine="pms", instrument="bb_flugelhorn", top_k=5, match_loudness=False)
    after_sc = forge.score_pair(f4_ref, after_wav, engine="pms", instrument="bb_flugelhorn", top_k=5, match_loudness=False)
    after_x, _ = load_wav_mono(after_wav, target_sr=FS)
    crk_f4 = detect_crackles(after_x, sr=sr)

    # 2. BbTrumpet byte-exact verification
    trp_before = out_dir / "_bb_trumpet_before_f32.wav"
    assert trp_before.is_file(), f"Missing {trp_before}"
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        ev = tdp / "trp.events"
        trp_after = tdp / "trp_after.wav"
        write_manifest_events(manifest, "bb_trumpet", "f4-vib-sweep", ev, trp_after)
        render_candidate("pms", "bb_trumpet", ev, trp_after, seed=SEED)
        _, tb = wavfile.read(str(trp_before))
        _, ta = wavfile.read(str(trp_after))
        assert tb.shape == ta.shape, f"BbTrumpet shape mismatch: {tb.shape} vs {ta.shape}"
        trp_max_diff = float(np.max(np.abs(tb.astype(np.float64) - ta.astype(np.float64))))

    # 3. Expressive 12s phrase
    phrase_dir = out_dir / "phrase_12s"
    ref_12s_wav = phrase_dir / "00_ref_12s.wav"
    inv_events = phrase_dir / "phrase_12s.events"
    p_before = phrase_dir / "01_before_e788369.wav"
    p_after = phrase_dir / "02_after_sysid.wav"
    ref_12s_x, _ = load_wav_mono(ref_12s_wav, target_sr=FS)
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "phrase_after_raw.wav"
        render_candidate("pms", "bb_flugelhorn", inv_events, raw, seed=SEED)
        ax, _ = load_wav_mono(raw, target_sr=FS)
        am, _ = match_active_rms(ax, ref_12s_x, sr=sr, tol_db=0.001)
        write_wav_pcm16(p_after, am, sr=sr)

    p_before_sc = forge.score_pair(ref_12s_wav, p_before, engine="pms", instrument="bb_flugelhorn", top_k=5, match_loudness=False)
    p_after_sc = forge.score_pair(ref_12s_wav, p_after, engine="pms", instrument="bb_flugelhorn", top_k=5, match_loudness=False)
    p_after_x, _ = load_wav_mono(p_after, target_sr=FS)
    crk_phrase = detect_crackles(p_after_x, sr=sr)
    p_after_rms_err = verify_pcm16_rms_err_db(p_after, ref_12s_x, sr=sr)

    # 4. All 5 flugelhorn manifest cases summary
    all_cases: Dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        for ck in ["f3", "bb3", "f4", "f4-ff", "bb4"]:
            rp = REPO_ROOT / "ref" / manifest["bb_flugelhorn"][ck]["ref"]
            rx, _ = load_wav_mono(rp, target_sr=FS)
            sw = tdp / f"{ck}.wav"
            render_manifest_case_to_wav(manifest, "bb_flugelhorn", ck, sw, ref_x=rx)
            sc = forge.score_pair(rp, sw, engine="pms", instrument="bb_flugelhorn", top_k=3, match_loudness=False)
            sx, _ = load_wav_mono(sw, target_sr=FS)
            cr = detect_crackles(sx, sr=sr)
            all_cases[ck] = {
                "jepa": round(float(sc.composite_energy), 4),
                "mel_db": round(float(sc.mel_l1_db), 3),
                "phase_err": round(float(sc.phase_coherence_err), 4),
                "skew_err": round(float(sc.waveform_skew_err), 4),
                "crackles": int(cr["crackle_count"]),
            }

    total_crackles = int(crk_f4["crackle_count"]) + int(crk_phrase["crackle_count"])
    verdict = (
        "KEEP"
        if (
            after_sc.composite_energy < before_sc.composite_energy
            and after_sc.phase_coherence_err <= 0.30
            and total_crackles == 0
            and trp_max_diff == 0.0
        )
        else "KILL"
    )

    rep = SysIdReport(
        slice_id="S2_M2a_brass_flugelhorn",
        family="brass",
        instrument="bb_flugelhorn",
        verdict=verdict,
        jepa_before=round(float(before_sc.composite_energy), 5),
        jepa_after=round(float(after_sc.composite_energy), 5),
        mel_before_db=round(float(before_sc.mel_l1_db), 3),
        mel_after_db=round(float(after_sc.mel_l1_db), 3),
        phase_before=round(float(before_sc.phase_coherence_err), 4),
        phase_after=round(float(after_sc.phase_coherence_err), 4),
        skew_before=round(float(before_sc.waveform_skew_err), 4),
        skew_after=round(float(after_sc.waveform_skew_err), 4),
        crackles=total_crackles,
        gate_issues=0 if trp_max_diff == 0.0 else 1,
        ref_wav=str(f4_ref.relative_to(REPO_ROOT)),
        before_wav=str(before_wav.relative_to(REPO_ROOT)),
        after_wav=str(after_wav.relative_to(REPO_ROOT)),
        rust_files_modified=["src/trumpet_classic.rs"],
        notes="M2a Brass Harmonic-Phase & Lip-Closure Inversion gated strictly to BbFlugelhorn | EbFlugelhorn in src/trumpet_classic.rs.",
        extra={
            "bb_trumpet_max_abs_diff": trp_max_diff,
            "f4_before_rms_err_db": round(before_rms_err, 6),
            "f4_after_rms_err_db": round(after_rms_err, 6),
            "phrase_12s": {
                "ref_wav": str(ref_12s_wav.relative_to(REPO_ROOT)),
                "before_wav": str(p_before.relative_to(REPO_ROOT)),
                "after_wav": str(p_after.relative_to(REPO_ROOT)),
                "jepa_before": round(float(p_before_sc.composite_energy), 5),
                "jepa_after": round(float(p_after_sc.composite_energy), 5),
                "mel_before_db": round(float(p_before_sc.mel_l1_db), 3),
                "mel_after_db": round(float(p_after_sc.mel_l1_db), 3),
                "phase_before": round(float(p_before_sc.phase_coherence_err), 4),
                "phase_after": round(float(p_after_sc.phase_coherence_err), 4),
                "skew_before": round(float(p_before_sc.waveform_skew_err), 4),
                "skew_after": round(float(p_after_sc.waveform_skew_err), 4),
                "crackles": int(crk_phrase["crackle_count"]),
                "after_rms_err_db": round(p_after_rms_err, 6),
            },
            "all_flugelhorn_cases": all_cases,
        },
    )
    report_path = out_dir / "report.json"
    report_path.write_text(json.dumps(rep.to_dict(), indent=2) + "\n", encoding="utf-8")

    # Remove internal temp reference f32 wav after verification
    trp_before.unlink(missing_ok=True)

    print(json.dumps(rep.to_dict(), indent=2), flush=True)
    return rep.to_dict()


def main() -> int:
    ap = argparse.ArgumentParser(description="M2a Brass Harmonic-Phase & Lip-Closure SysID")
    ap.add_argument("--analyze", action="store_true", help="Analyze ref vs synth physics across flugelhorn refs")
    ap.add_argument("--capture-baseline", action="store_true", help="Freeze baseline e788369 WAVs before editing")
    ap.add_argument("--verify-export", action="store_true", help="Render after WAVs, verify BbTrumpet byte-exact, write report.json")
    ap.add_argument("--out-dir", type=Path, default=REPO_ROOT / "out" / "sysid_wave1" / "brass")
    args = ap.parse_args()

    if args.capture_baseline:
        run_capture_baseline(args.out_dir)
    if args.analyze:
        run_analyze(args.out_dir / "analysis.json")
    if args.verify_export:
        run_verify_export(args.out_dir)
    if not (args.capture_baseline or args.analyze or args.verify_export):
        run_analyze()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
