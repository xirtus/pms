"""Frozen Phase-0 Serial Spine contracts for Acoustic SysID Reverse-Engineering."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class BiquadStage:
    kind: str  # "peaking" | "low_shelf" | "high_shelf" | "lowpass" | "highpass"
    freq_hz: float
    q: float
    gain_db: float = 0.0

    def to_rust_snippet(self) -> str:
        if self.kind in ("lowpass", "highpass"):
            return f"Biquad::{self.kind}(fs, {self.freq_hz:.1f}, {self.q:.3f})"
        return f"Biquad::{self.kind}(fs, {self.freq_hz:.1f}, {self.q:.3f}, {self.gain_db:+.2f})"


@dataclass
class ExciterFitResult:
    family: str
    instrument: str
    ref_skewness: float
    before_skewness: float
    after_skewness: float
    ref_phase_lock: float
    before_phase_err: float
    after_phase_err: float
    fitted_params: Dict[str, float] = field(default_factory=dict)


@dataclass
class KlTractResult:
    voice: str
    order: int
    reflection_k: List[float]
    area_fn: List[float]
    formants_hz: List[float]
    estimated_rd: float
    mel_before_db: float
    mel_after_db: float


@dataclass
class SysIdReport:
    slice_id: str
    family: str
    instrument: str
    verdict: str  # "KEEP" | "KILL"
    jepa_before: float
    jepa_after: float
    mel_before_db: float
    mel_after_db: float
    phase_before: float
    phase_after: float
    skew_before: float
    skew_after: float
    crackles: int
    gate_issues: int
    ref_wav: str
    before_wav: str
    after_wav: str
    rust_files_modified: List[str] = field(default_factory=list)
    notes: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
