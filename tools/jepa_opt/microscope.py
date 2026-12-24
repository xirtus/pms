"""Transition-Surprise Timestamp Microscope for Soma-Audio-JEPA.

Pinpoints exact timestamps where a synthesized candidate 'breaks the illusion' relative
to a real acoustic reference by combining:
  - JEPA Transition Surprise z-score (catches abrupt unnatural dynamics like 0:36 knob-twist)
  - Latent distance, harmonic phase coherence error, waveform skewness error,
    spectral flux / centroid velocity, HF/LF EQ tilt, and active RMS dips.

Merges adjacent peaks (>= 0.6 s min separation) and classifies severity and
likely physical mechanism.
"""
from __future__ import annotations

from typing import List

import numpy as np
from scipy.ndimage import uniform_filter1d

from .features import (
    DELTA_RMS_SLICE,
    IDX_CENTROID_VEL,
    IDX_HF_LF_RATIO,
    IDX_INTERHARM_NOISE,
    IDX_PHASE_COHERENCE,
    IDX_RMS_DB,
    IDX_SKEWNESS,
    IDX_SPECTRAL_FLUX,
    MEL_DB_SCALE,
    MEL_SLICE,
    active_frame_mask,
    extract_features,
)
from .jepa_model import AudioInput, SomaAudioJepa
from .schema import AudioFrameFeatures, TimestampAnomaly


def _classify_mechanism(
    surprise_z: float,
    phase_err: float,
    skew_err: float,
    mel_err_db: float,
    cvel_err: float,
    delta_rms_err: float,
    hf_lf_err: float,
    rms_drop_db: float,
    hf_crackle_score: float,
) -> str:
    """Attribute an anomaly window to its most likely physical DSP mechanism."""
    # Score each candidate mechanism on normalized physical evidence
    scores = {
        # Abrupt filter sweep / knob-twist: high transition surprise + centroid velocity + delta RMS
        "filter_knob_twist": (
            (1.2 * cvel_err + 0.9 * delta_rms_err + 0.75 * surprise_z)
            if surprise_z >= 1.2
            else 0.35 * cvel_err + 0.25 * surprise_z
        ),
        # Phase/flute collapse: phase coherence & waveform skew collapse while Mel stays modest
        "phase_flute_collapse": (
            3.2 * phase_err
            + 1.6 * skew_err
            - 0.12 * max(0.0, mel_err_db - 3.0)
        ),
        # Static / broadband guitar-amp EQ imbalance: strong HF/LF tilt + Mel error, low surprise
        "guitar_amp_eq_imbalance": (
            2.0 * hf_lf_err
            + 0.28 * mel_err_db
            - 0.35 * max(0.0, surprise_z - 1.2)
        ),
        # Timid slur dip: candidate drops noticeably in RMS relative to reference
        "timid_slur_dip": (
            0.35 * max(0.0, rms_drop_db - 2.0)
            + 0.20 * max(0.0, surprise_z - 0.5)
        ),
        # HF crackle / swish: excess HF spectral flux + inter-harmonic noise
        "hf_crackle_or_swish": (
            1.4 * hf_crackle_score
        ),
    }
    return max(scores, key=scores.get)


def _classify_severity(
    combined_peak: float,
    surprise_z: float,
    phase_err: float,
    skew_err: float,
    mel_err_db: float,
) -> str:
    if (
        surprise_z >= 3.5
        or combined_peak >= 3.5
        or phase_err >= 0.45
        or skew_err >= 0.80
        or mel_err_db >= 12.0
    ):
        return "breaks_the_illusion"
    if (
        surprise_z >= 1.8
        or combined_peak >= 1.8
        or phase_err >= 0.22
        or skew_err >= 0.40
        or mel_err_db >= 6.0
    ):
        return "clear"
    return "barely_audible"


def find_anomalies(
    jepa: SomaAudioJepa,
    ref_path: AudioInput,
    cand_path: AudioInput,
    top_k: int = 5,
    min_separation_s: float = 0.6,
    min_score_threshold: float = 0.25,
) -> List[TimestampAnomaly]:
    """Find top-K timestamped 'breaks-the-illusion' anomalies along a candidate clip."""
    feat_ref = ref_path if isinstance(ref_path, AudioFrameFeatures) else extract_features(ref_path)
    feat_cand = cand_path if isinstance(cand_path, AudioFrameFeatures) else extract_features(cand_path)

    m_ref = np.asarray(feat_ref.matrix, dtype=np.float32)
    m_cand = np.asarray(feat_cand.matrix, dtype=np.float32)
    T = min(m_ref.shape[0], m_cand.shape[0])
    if T == 0:
        return []

    m_ref = m_ref[:T]
    m_cand = m_cand[:T]
    times = np.asarray(feat_ref.times_s[:T], dtype=np.float64)
    hop_s = feat_ref.hop_samples / float(feat_ref.sample_rate)

    active = active_frame_mask(feat_ref)[:T] | active_frame_mask(feat_cand)[:T]
    if not np.any(active):
        return []

    # 1. JEPA latents & excess transition surprise z-score
    z_ref = jepa.encode(m_ref, use_ema=False)
    z_cand = jepa.encode(m_cand, use_ema=False)
    latent_dist = np.linalg.norm(z_cand - z_ref, axis=1)

    s_ref = jepa.transition_surprise_series(m_ref)
    s_cand = jepa.transition_surprise_series(m_cand)
    excess_s = np.maximum(0.0, s_cand - s_ref)
    s_scale = float(max(jepa.surprise_std, np.std(s_ref[active]) if np.any(active) else 0.15, 0.15))
    surprise_z = excess_s / s_scale

    # 2. Per-frame physics divergences
    phase_err = np.abs(m_cand[:, IDX_PHASE_COHERENCE] - m_ref[:, IDX_PHASE_COHERENCE])
    skew_err = np.abs(m_cand[:, IDX_SKEWNESS] - m_ref[:, IDX_SKEWNESS])
    mel_err_db = np.mean(np.abs(m_cand[:, MEL_SLICE] - m_ref[:, MEL_SLICE]), axis=1) * MEL_DB_SCALE
    flux_err = np.abs(m_cand[:, IDX_SPECTRAL_FLUX] - m_ref[:, IDX_SPECTRAL_FLUX])
    cvel_err = np.abs(m_cand[:, IDX_CENTROID_VEL] - m_ref[:, IDX_CENTROID_VEL])
    delta_rms_err = np.mean(np.abs(m_cand[:, DELTA_RMS_SLICE] - m_ref[:, DELTA_RMS_SLICE]), axis=1)
    hf_lf_err = np.abs(m_cand[:, IDX_HF_LF_RATIO] - m_ref[:, IDX_HF_LF_RATIO])
    rms_drop_db = np.maximum(0.0, (m_ref[:, IDX_RMS_DB] - m_cand[:, IDX_RMS_DB]) * MEL_DB_SCALE)
    hnr_excess = np.maximum(0.0, m_cand[:, IDX_INTERHARM_NOISE] - m_ref[:, IDX_INTERHARM_NOISE])
    hf_band_excess = np.mean(np.maximum(0.0, m_cand[:, 18:24] - m_ref[:, 18:24]), axis=1) * MEL_DB_SCALE
    hf_crackle = 0.7 * flux_err + 2.5 * hnr_excess + 0.08 * hf_band_excess

    # 3. Combined anomaly salience curve (3-frame = 60 ms smoothing)
    lat_denom = float(max(1.0, np.median(latent_dist[active]) + 0.5))
    raw_salience = (
        0.40 * surprise_z
        + 0.25 * (latent_dist / lat_denom)
        + 1.60 * phase_err
        + 0.85 * skew_err
        + 0.45 * (flux_err + cvel_err)
        + 0.10 * mel_err_db
    )
    raw_salience = np.where(active, raw_salience, 0.0)
    salience = uniform_filter1d(raw_salience, size=min(3, T)) if T >= 3 else raw_salience

    # 4. Greedy non-maximum suppression with >= min_separation_s spacing
    sep_frames = max(1, int(round(min_separation_s / hop_s)))
    suppressed = np.zeros(T, dtype=bool)
    anomalies: List[TimestampAnomaly] = []

    for _ in range(max(0, int(top_k))):
        cand_curve = np.where(suppressed, -1.0, salience)
        idx = int(np.argmax(cand_curve))
        peak_val = float(cand_curve[idx])
        if peak_val < min_score_threshold:
            break

        # Determine contiguous half-max window around peak
        half_thresh = 0.5 * peak_val
        lo = idx
        while lo > 0 and salience[lo - 1] >= half_thresh and (idx - lo) < sep_frames:
            lo -= 1
        hi = idx
        while hi + 1 < T and salience[hi + 1] >= half_thresh and (hi - idx) < sep_frames:
            hi += 1

        win_slice = slice(max(0, lo), min(T, hi + 1))
        window_s = float(np.clip((hi - lo + 1) * hop_s, 0.06, 2.0))

        w_surprise_z = float(np.max(surprise_z[win_slice]))
        w_latent = float(np.mean(latent_dist[win_slice]))
        w_phase = float(np.mean(phase_err[win_slice]))
        w_skew = float(np.mean(skew_err[win_slice]))
        w_mel_db = float(np.mean(mel_err_db[win_slice]))
        w_cvel = float(np.max(cvel_err[win_slice]))
        w_delta_rms = float(np.max(delta_rms_err[win_slice]))
        w_hf_lf = float(np.mean(hf_lf_err[win_slice]))
        w_rms_drop = float(np.max(rms_drop_db[win_slice]))
        w_crackle = float(np.max(hf_crackle[win_slice]))

        severity = _classify_severity(peak_val, w_surprise_z, w_phase, w_skew, w_mel_db)
        mechanism = _classify_mechanism(
            surprise_z=w_surprise_z,
            phase_err=w_phase,
            skew_err=w_skew,
            mel_err_db=w_mel_db,
            cvel_err=w_cvel,
            delta_rms_err=w_delta_rms,
            hf_lf_err=w_hf_lf,
            rms_drop_db=w_rms_drop,
            hf_crackle_score=w_crackle,
        )

        anomalies.append(
            TimestampAnomaly(
                time_s=float(times[idx]),
                window_s=window_s,
                surprise_z=w_surprise_z,
                latent_dist=w_latent,
                skew_err=w_skew,
                phase_err=w_phase,
                mel_err_db=w_mel_db,
                severity=severity,
                likely_mechanism=mechanism,
            )
        )

        sup_lo = max(0, idx - sep_frames)
        sup_hi = min(T, idx + sep_frames + 1)
        suppressed[sup_lo:sup_hi] = True

    return anomalies
