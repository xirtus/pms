"""Frozen Phase-0 Serial Spine contracts for Soma-Audio-JEPA (PMS + VOX)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class AudioFrameFeatures:
    """Multi-physics frame representation (20 ms hop, 48 kHz canonical).

    Captures what Mel-L1 misses: harmonic phase coherence, waveform skewness/kurtosis
    (brass lip-closure pulse vs sinusoidal flute), inter-harmonic residual ratio,
    and modulation/scattering energy alongside log-mel bands.
    """
    sample_rate: int
    hop_samples: int
    times_s: List[float]
    # Shape: [T, D] flattened or nested float lists for JSON/NumPy interop
    feature_dim: int
    feature_names: List[str]
    # Stored as numpy ndarray at runtime; optional list when serialized
    matrix: Any = None


@dataclass
class TimestampAnomaly:
    """Single timestamped 'breaks-the-illusion' catch from JEPA Transition Surprise."""
    time_s: float
    window_s: float
    surprise_z: float
    latent_dist: float
    skew_err: float
    phase_err: float
    mel_err_db: float
    severity: str  # "barely_audible" | "clear" | "breaks_the_illusion"
    likely_mechanism: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class JepaScore:
    """Unified Soma-Audio-JEPA perceptual + physical evaluation score."""
    engine: str  # "pms" | "vox"
    instrument: str
    ref_path: str
    cand_path: str
    latent_l2: float
    transition_surprise_mean: float
    transition_surprise_p95: float
    phase_coherence_err: float
    waveform_skew_err: float
    mel_l1_db: float
    composite_energy: float  # Lower is closer to real human/acoustic manifold
    elapsed_ms: float
    top_anomalies: List[TimestampAnomaly] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["top_anomalies"] = [a.to_dict() for a in self.top_anomalies]
        return d


@dataclass
class OraclePair:
    """Labeled ground-truth pair for J0-Audio falsification & ranking benchmark."""
    pair_id: str
    engine: str  # "pms" | "vox"
    instrument: str
    ref_path: str
    better_path: str
    worse_path: str
    better_label: str
    worse_label: str
    known_defect_timestamps_s: List[float] = field(default_factory=list)
    defect_category: str = ""
    notes: str = ""


@dataclass
class ForgeVerdict:
    """Strict KEEP / KILL / REPAIR gate verdict from jepa_forge."""
    verdict: str  # "KEEP" | "KILL" | "REPAIR"
    engine: str
    instrument: str
    before_energy: float
    after_energy: float
    delta_energy: float
    before_mel_db: float
    after_mel_db: float
    gate_passed: bool
    reason: str
    artifacts: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
