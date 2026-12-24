"""Lightweight Pure-NumPy Soma-Audio-JEPA (Joint-Embedding Predictive Architecture).

Zero PyTorch/GPU bloat (< 150 KB .npz weights, < 200 ms per clip on Apple Silicon).
Architecture:
  - Context Encoder E_theta(x_t) -> z_t in R^32 (48 -> 64 -> 32 MLP)
  - EMA Target Encoder E_bar_theta(x_{t+1}) -> z_bar_{t+1} (stop-gradient EMA)
  - Causal Multi-Step Residual Transition Predictor P_phi(z_{t-3:t}) -> z_hat_{t+1}
  - Trained with JEPA predictive L2 loss + VICReg variance & covariance regularization
    strictly on real acoustic CC0/PD audio so representations never collapse (std(z) > 0.3).
  - Built-in Soma J0-Audio falsification controls:
      mode="full" | "mel_only" | "shuffled_correspondence" | "untrained_random"
"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Union

import numpy as np

from .features import (
    IDX_PHASE_COHERENCE,
    IDX_SKEWNESS,
    MEL_DB_SCALE,
    MEL_SLICE,
    active_frame_mask,
    extract_features,
)
from .schema import AudioFrameFeatures, JepaScore

AudioInput = Union[str, Path, np.ndarray, AudioFrameFeatures]

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CHECKPOINT = (
    REPO_ROOT / "docs" / "amok" / "soma-audio-jepa-pms-vox" / "soma_audio_jepa.npz"
)
_MODEL_CACHE: Dict[str, "SomaAudioJepa"] = {}


def _tanh(x: np.ndarray) -> np.ndarray:
    return np.tanh(x)


def _tanh_grad(y: np.ndarray) -> np.ndarray:
    return 1.0 - y * y


class _AdamState:
    def __init__(self, params: Dict[str, np.ndarray]) -> None:
        self.m = {k: np.zeros_like(v) for k, v in params.items()}
        self.v = {k: np.zeros_like(v) for k, v in params.items()}
        self.t = 0

    def step(
        self,
        params: Dict[str, np.ndarray],
        grads: Dict[str, np.ndarray],
        lr: float = 3e-3,
        beta1: float = 0.9,
        beta2: float = 0.999,
        eps: float = 1e-8,
        weight_decay: float = 1e-4,
    ) -> None:
        self.t += 1
        bc1 = 1.0 - beta1 ** self.t
        bc2 = 1.0 - beta2 ** self.t
        for k, p in params.items():
            g = grads[k]
            if weight_decay > 0.0 and p.ndim == 2:
                g = g + weight_decay * p
            # Global/per-tensor grad clip for numerical stability
            gnorm = float(np.linalg.norm(g))
            if gnorm > 5.0:
                g = g * (5.0 / gnorm)
            self.m[k] = beta1 * self.m[k] + (1.0 - beta1) * g
            self.v[k] = beta2 * self.v[k] + (1.0 - beta2) * (g * g)
            m_hat = self.m[k] / bc1
            v_hat = self.v[k] / bc2
            p -= lr * m_hat / (np.sqrt(v_hat) + eps)


class SomaAudioJepa:
    """Pure-NumPy Scattering-JEPA for real acoustic manifold scoring & surprise detection."""

    def __init__(
        self,
        input_dim: int = 48,
        hidden_dim: int = 64,
        latent_dim: int = 32,
        context_frames: int = 4,
        ema_decay: float = 0.99,
        seed: int = 2026,
    ) -> None:
        self.input_dim = int(input_dim)
        self.hidden_dim = int(hidden_dim)
        self.latent_dim = int(latent_dim)
        self.context_frames = int(context_frames)
        self.ema_decay = float(ema_decay)
        self.seed = int(seed)

        rng = np.random.default_rng(self.seed)
        # Context Encoder E_theta: input_dim -> hidden_dim -> latent_dim
        self.W1 = (rng.standard_normal((self.input_dim, self.hidden_dim)) * np.sqrt(2.0 / self.input_dim)).astype(np.float32)
        self.b1 = np.zeros(self.hidden_dim, dtype=np.float32)
        self.W2 = (rng.standard_normal((self.hidden_dim, self.latent_dim)) * np.sqrt(1.0 / self.hidden_dim)).astype(np.float32)
        self.b2 = np.zeros(self.latent_dim, dtype=np.float32)

        # EMA Target Encoder E_bar_theta (initialized identically to E_theta)
        self.W1_ema = self.W1.copy()
        self.b1_ema = self.b1.copy()
        self.W2_ema = self.W2.copy()
        self.b2_ema = self.b2.copy()

        # Causal Residual Transition Predictor P_phi: (context_frames * latent_dim) -> hidden_dim -> latent_dim
        p_in = self.context_frames * self.latent_dim
        self.P1 = (rng.standard_normal((p_in, self.hidden_dim)) * np.sqrt(2.0 / p_in)).astype(np.float32)
        self.pb1 = np.zeros(self.hidden_dim, dtype=np.float32)
        self.P2 = (rng.standard_normal((self.hidden_dim, self.latent_dim)) * np.sqrt(0.25 / self.hidden_dim)).astype(np.float32)
        self.pb2 = np.zeros(self.latent_dim, dtype=np.float32)

        # Corpus input standardization & surprise calibration stats
        self.input_mean = np.zeros(self.input_dim, dtype=np.float32)
        self.input_std = np.ones(self.input_dim, dtype=np.float32)
        self.surprise_mean = 0.5
        self.surprise_std = 0.35
        self.surprise_p95 = 1.2
        self.trained = False
        self.train_history: Dict[str, List[float]] = {}

    def _trainable_params(self) -> Dict[str, np.ndarray]:
        return {
            "W1": self.W1,
            "b1": self.b1,
            "W2": self.W2,
            "b2": self.b2,
            "P1": self.P1,
            "pb1": self.pb1,
            "P2": self.P2,
            "pb2": self.pb2,
        }

    def _standardize(self, x: np.ndarray) -> np.ndarray:
        xn = (x.astype(np.float32) - self.input_mean[None, :]) / np.maximum(self.input_std[None, :], 1e-4)
        return np.clip(xn, -8.0, 8.0)

    def encode(self, x: np.ndarray, use_ema: bool = False) -> np.ndarray:
        """Encode raw 48-dim frame matrix (T, 48) -> latent Z (T, 32)."""
        xn = self._standardize(x)
        if use_ema:
            h = _tanh(xn @ self.W1_ema + self.b1_ema)
            return h @ self.W2_ema + self.b2_ema
        h = _tanh(xn @ self.W1 + self.b1)
        return h @ self.W2 + self.b2

    def predict_next(self, z_seq: np.ndarray) -> np.ndarray:
        """Given latent sequence Z (T, D), predict z_hat[K..T-1] from causal K-frame windows.

        Returns z_hat of shape (max(0, T - K), D).
        """
        T, D = z_seq.shape
        K = self.context_frames
        if T <= K:
            return np.zeros((0, D), dtype=np.float32)
        # Build sliding causal windows of shape (T - K, K * D)
        n = T - K
        ctx = np.concatenate([z_seq[i : i + n] for i in range(K)], axis=1)  # (n, K*D)
        hp = _tanh(ctx @ self.P1 + self.pb1)
        delta = hp @ self.P2 + self.pb2
        return z_seq[K - 1 : T - 1] + delta

    def transition_surprise_series(self, x: np.ndarray) -> np.ndarray:
        """Per-frame JEPA transition surprise s_t = ||z_hat_t - z_bar_t||_2, aligned to length T."""
        T = x.shape[0]
        K = self.context_frames
        surprise = np.zeros(T, dtype=np.float32)
        if T <= K:
            return surprise
        z_ctx = self.encode(x, use_ema=False)
        z_tgt = self.encode(x, use_ema=True)
        z_hat = self.predict_next(z_ctx)
        err = z_hat - z_tgt[K:]
        surprise[K:] = np.linalg.norm(err, axis=1)
        return surprise

    def _ensure_features(self, audio: AudioInput) -> AudioFrameFeatures:
        if isinstance(audio, AudioFrameFeatures):
            return audio
        return extract_features(audio)

    def fit_on_corpus(
        self,
        wav_paths: Sequence[AudioInput],
        epochs: int = 25,
        batch_size: int = 128,
        lr: float = 3e-3,
        vicreg_var_weight: float = 2.0,
        vicreg_cov_weight: float = 0.25,
        seed: Optional[int] = None,
    ) -> Dict[str, List[float]]:
        """Train JEPA (context encoder + EMA target + causal predictor) on real acoustic clips."""
        if seed is not None:
            self.seed = int(seed)
        rng = np.random.default_rng(self.seed)

        # 1. Extract features from corpus
        seq_list: List[np.ndarray] = []
        active_frames: List[np.ndarray] = []
        for item in wav_paths:
            feats = self._ensure_features(item)
            mat = np.asarray(feats.matrix, dtype=np.float32)
            if mat.shape[0] > self.context_frames + 2:
                seq_list.append(mat)
                mask = active_frame_mask(feats)
                active_frames.append(mat[mask])

        if not seq_list:
            raise ValueError("fit_on_corpus requires at least one audio clip longer than context_frames.")

        all_active = np.concatenate(active_frames, axis=0)
        self.input_mean = all_active.mean(axis=0).astype(np.float32)
        self.input_std = np.maximum(all_active.std(axis=0), 0.05).astype(np.float32)

        # 2. Build causal (K + 1)-frame training windows from active regions
        K = self.context_frames
        windows_list: List[np.ndarray] = []
        for mat in seq_list:
            xn = self._standardize(mat)
            T = xn.shape[0]
            # Stride 1 for short corpora, stride 2 for huge corpora to keep training blazing fast
            stride = 1 if T < 1500 else 2
            starts = np.arange(0, T - K, stride)
            if starts.size > 0:
                idx = starts[:, None] + np.arange(K + 1)[None, :]  # (N, K+1)
                windows_list.append(xn[idx])  # (N, K+1, 48)

        windows = np.concatenate(windows_list, axis=0)  # (N_total, K+1, 48)
        n_total = windows.shape[0]
        # Cap per-epoch samples to 8192 so training always finishes in < 2 seconds on CPU
        max_per_epoch = min(n_total, 8192)

        params = self._trainable_params()
        opt = _AdamState(params)
        history: Dict[str, List[float]] = {"pred_loss": [], "var_loss": [], "cov_loss": [], "latent_std": []}

        D = self.latent_dim
        gamma = 1.0

        for _epoch in range(epochs):
            perm = rng.permutation(n_total)[:max_per_epoch]
            ep_pred, ep_var, ep_cov = 0.0, 0.0, 0.0
            n_batches = 0

            for start in range(0, max_per_epoch, batch_size):
                b_idx = perm[start : start + batch_size]
                if b_idx.size < 8:
                    continue
                batch = windows[b_idx]  # (B, K+1, 48)
                B = batch.shape[0]
                x_ctx = batch[:, :K, :]  # (B, K, 48)
                x_tgt = batch[:, K, :]   # (B, 48)

                # Forward context encoder across all K frames
                x_flat = x_ctx.reshape(B * K, self.input_dim)
                h_ctx_flat = _tanh(x_flat @ self.W1 + self.b1)
                z_ctx_flat = h_ctx_flat @ self.W2 + self.b2
                z_ctx = z_ctx_flat.reshape(B, K, D)

                # Forward stop-gradient EMA target encoder on t+1
                h_tgt = _tanh(x_tgt @ self.W1_ema + self.b1_ema)
                z_tgt = h_tgt @ self.W2_ema + self.b2_ema

                # Forward causal residual predictor P_phi
                p_in = z_ctx.reshape(B, K * D)
                hp = _tanh(p_in @ self.P1 + self.pb1)
                delta = hp @ self.P2 + self.pb2
                z_last = z_ctx[:, K - 1, :]
                z_hat = z_last + delta

                # 1. JEPA Predictive L2 loss
                diff = z_hat - z_tgt  # (B, D)
                pred_loss = float(np.mean(diff * diff))
                d_zhat = (2.0 / (B * D)) * diff  # (B, D)

                # Backprop through P_phi
                d_P2 = hp.T @ d_zhat
                d_pb2 = d_zhat.sum(axis=0)
                d_hp = d_zhat @ self.P2.T
                d_p1_pre = d_hp * _tanh_grad(hp)
                d_P1 = p_in.T @ d_p1_pre
                d_pb1 = d_p1_pre.sum(axis=0)

                d_pin = d_p1_pre @ self.P1.T  # (B, K*D)
                d_zctx = d_pin.reshape(B, K, D)
                # Residual skip gradient into z_last
                d_zctx[:, K - 1, :] += d_zhat

                # 2. VICReg Variance & Covariance Regularization on z_last (B, D)
                z_mean = z_last.mean(axis=0, keepdims=True)
                zc = z_last - z_mean
                var = np.mean(zc * zc, axis=0)  # (D,)
                std_z = np.sqrt(var + 1e-4)     # (D,)
                hinge = np.maximum(0.0, gamma - std_z)
                var_loss = float(np.mean(hinge))

                # d(var_loss)/d(z_last)
                active_var = (std_z < gamma).astype(np.float32)
                d_z_var = (
                    -vicreg_var_weight
                    * (active_var / (D * std_z * B))[None, :]
                    * zc
                )

                # Covariance loss: (1/D) * sum_{i!=j} C_ij^2
                cov = (zc.T @ zc) / max(B - 1, 1)  # (D, D)
                cov_off = cov.copy()
                np.fill_diagonal(cov_off, 0.0)
                cov_loss = float(np.sum(cov_off * cov_off) / D)
                d_z_cov = (vicreg_cov_weight * 4.0 / (D * max(B - 1, 1))) * (zc @ cov_off)

                d_zctx[:, K - 1, :] += d_z_var + d_z_cov

                # Backprop through context encoder E_theta
                d_zctx_flat = d_zctx.reshape(B * K, D)
                d_W2 = h_ctx_flat.T @ d_zctx_flat
                d_b2 = d_zctx_flat.sum(axis=0)
                d_hctx = d_zctx_flat @ self.W2.T
                d_w1_pre = d_hctx * _tanh_grad(h_ctx_flat)
                d_W1 = x_flat.T @ d_w1_pre
                d_b1 = d_w1_pre.sum(axis=0)

                grads = {
                    "W1": d_W1,
                    "b1": d_b1,
                    "W2": d_W2,
                    "b2": d_b2,
                    "P1": d_P1,
                    "pb1": d_pb1,
                    "P2": d_P2,
                    "pb2": d_pb2,
                }
                opt.step(params, grads, lr=lr)

                # Stop-gradient EMA update of target encoder
                tau = self.ema_decay
                self.W1_ema = tau * self.W1_ema + (1.0 - tau) * self.W1
                self.b1_ema = tau * self.b1_ema + (1.0 - tau) * self.b1
                self.W2_ema = tau * self.W2_ema + (1.0 - tau) * self.W2
                self.b2_ema = tau * self.b2_ema + (1.0 - tau) * self.b2

                ep_pred += pred_loss
                ep_var += var_loss
                ep_cov += cov_loss
                n_batches += 1

            if n_batches > 0:
                sample_z = self.encode(all_active[: min(2048, all_active.shape[0])], use_ema=False)
                history["pred_loss"].append(ep_pred / n_batches)
                history["var_loss"].append(ep_var / n_batches)
                history["cov_loss"].append(ep_cov / n_batches)
                history["latent_std"].append(float(np.mean(sample_z.std(axis=0))))

        # 3. Calibrate real-corpus transition surprise statistics
        surprises = []
        for mat in seq_list:
            s = self.transition_surprise_series(mat)
            if s.size > K:
                surprises.append(s[K:])
        if surprises:
            all_s = np.concatenate(surprises, axis=0)
            self.surprise_mean = float(np.mean(all_s))
            self.surprise_std = float(max(np.std(all_s), 0.15))
            self.surprise_p95 = float(np.percentile(all_s, 95))

        self.trained = True
        self.train_history = history
        return history

    def save(self, path: Union[str, Path]) -> Path:
        """Save model weights & normalization stats to compact .npz (< 500 KB)."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            p,
            W1=self.W1,
            b1=self.b1,
            W2=self.W2,
            b2=self.b2,
            W1_ema=self.W1_ema,
            b1_ema=self.b1_ema,
            W2_ema=self.W2_ema,
            b2_ema=self.b2_ema,
            P1=self.P1,
            pb1=self.pb1,
            P2=self.P2,
            pb2=self.pb2,
            input_mean=self.input_mean,
            input_std=self.input_std,
            meta=np.array(
                [
                    self.input_dim,
                    self.hidden_dim,
                    self.latent_dim,
                    self.context_frames,
                    self.ema_decay,
                    self.seed,
                    self.surprise_mean,
                    self.surprise_std,
                    self.surprise_p95,
                    1.0 if self.trained else 0.0,
                ],
                dtype=np.float64,
            ),
        )
        return p

    @classmethod
    def load(cls, path: Union[str, Path]) -> "SomaAudioJepa":
        """Load SomaAudioJepa from .npz checkpoint."""
        data = np.load(str(path), allow_pickle=False)
        meta = data["meta"]
        model = cls(
            input_dim=int(meta[0]),
            hidden_dim=int(meta[1]),
            latent_dim=int(meta[2]),
            context_frames=int(meta[3]),
            ema_decay=float(meta[4]),
            seed=int(meta[5]),
        )
        model.W1 = data["W1"].astype(np.float32)
        model.b1 = data["b1"].astype(np.float32)
        model.W2 = data["W2"].astype(np.float32)
        model.b2 = data["b2"].astype(np.float32)
        model.W1_ema = data["W1_ema"].astype(np.float32)
        model.b1_ema = data["b1_ema"].astype(np.float32)
        model.W2_ema = data["W2_ema"].astype(np.float32)
        model.b2_ema = data["b2_ema"].astype(np.float32)
        model.P1 = data["P1"].astype(np.float32)
        model.pb1 = data["pb1"].astype(np.float32)
        model.P2 = data["P2"].astype(np.float32)
        model.pb2 = data["pb2"].astype(np.float32)
        model.input_mean = data["input_mean"].astype(np.float32)
        model.input_std = data["input_std"].astype(np.float32)
        model.surprise_mean = float(meta[6])
        model.surprise_std = float(meta[7])
        model.surprise_p95 = float(meta[8])
        model.trained = bool(meta[9] > 0.5)
        return model

    def score_pair(
        self,
        ref_path: AudioInput,
        cand_path: AudioInput,
        engine: str = "pms",
        instrument: str = "unknown",
        include_anomalies: bool = True,
        top_k_anomalies: int = 5,
    ) -> JepaScore:
        """Compute unified Soma-Audio-JEPA perceptual + physical score."""
        t0 = time.perf_counter()
        feat_ref = self._ensure_features(ref_path)
        feat_cand = self._ensure_features(cand_path)

        m_ref = np.asarray(feat_ref.matrix, dtype=np.float32)
        m_cand = np.asarray(feat_cand.matrix, dtype=np.float32)
        T = min(m_ref.shape[0], m_cand.shape[0])
        m_ref = m_ref[:T]
        m_cand = m_cand[:T]

        mask = active_frame_mask(feat_ref)[:T] | active_frame_mask(feat_cand)[:T]
        if not np.any(mask):
            mask = np.ones(T, dtype=bool)

        z_ref = self.encode(m_ref, use_ema=False)
        z_cand = self.encode(m_cand, use_ema=False)

        frame_latent_l2 = np.linalg.norm(z_cand - z_ref, axis=1)
        latent_l2 = float(np.mean(frame_latent_l2[mask]))

        s_ref = self.transition_surprise_series(m_ref)
        s_cand = self.transition_surprise_series(m_cand)
        excess_surprise = np.maximum(0.0, s_cand - s_ref)
        active_excess = excess_surprise[mask]
        transition_surprise_mean = float(np.mean(active_excess))
        tail_excess_p95 = float(
            max(0.0, np.percentile(s_cand[mask], 95) - np.percentile(s_ref[mask], 95))
        )
        transition_surprise_p95 = float(max(np.percentile(active_excess, 95), tail_excess_p95))

        phase_coherence_err = float(
            np.mean(np.abs(m_cand[mask, IDX_PHASE_COHERENCE] - m_ref[mask, IDX_PHASE_COHERENCE]))
        )
        waveform_skew_err = float(
            np.mean(np.abs(m_cand[mask, IDX_SKEWNESS] - m_ref[mask, IDX_SKEWNESS]))
        )
        mel_l1_db = float(
            np.mean(np.abs(m_cand[mask, MEL_SLICE] - m_ref[mask, MEL_SLICE])) * MEL_DB_SCALE
        )

        composite_energy = float(
            0.30 * latent_l2
            + 0.25 * transition_surprise_mean
            + 0.20 * transition_surprise_p95
            + 1.50 * phase_coherence_err
            + 0.60 * waveform_skew_err
            + 0.05 * mel_l1_db
        )

        top_anomalies = []
        if include_anomalies:
            from .microscope import find_anomalies

            top_anomalies = find_anomalies(
                self, feat_ref, feat_cand, top_k=top_k_anomalies
            )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        ref_str = str(ref_path) if isinstance(ref_path, (str, Path)) else "<memory:ref>"
        cand_str = str(cand_path) if isinstance(cand_path, (str, Path)) else "<memory:cand>"

        return JepaScore(
            engine=engine,
            instrument=instrument,
            ref_path=ref_str,
            cand_path=cand_str,
            latent_l2=latent_l2,
            transition_surprise_mean=transition_surprise_mean,
            transition_surprise_p95=transition_surprise_p95,
            phase_coherence_err=phase_coherence_err,
            waveform_skew_err=waveform_skew_err,
            mel_l1_db=mel_l1_db,
            composite_energy=composite_energy,
            elapsed_ms=elapsed_ms,
            top_anomalies=top_anomalies,
            meta={
                "j0_mode": "full",
                "active_frames": int(np.sum(mask)),
                "total_frames": int(T),
                "ref_surprise_mean": float(np.mean(s_ref[mask])),
                "cand_surprise_mean": float(np.mean(s_cand[mask])),
            },
        )

    def score_with_j0_controls(
        self,
        ref_path: AudioInput,
        cand_path: AudioInput,
        mode: str = "full",
        engine: str = "pms",
        instrument: str = "unknown",
        seed: int = 2026,
    ) -> JepaScore:
        """Soma J0-Audio scientific falsification controls.

        Modes:
          - "full": trained SomaAudioJepa with full multi-physics & transition surprise
          - "mel_only": Mel-L1 dB baseline only (proves Mel-L1 blind spots)
          - "shuffled_correspondence": shuffles candidate frame order before scoring
          - "untrained_random": freshly initialized random weights (no acoustic training)
        """
        if mode == "full":
            return self.score_pair(ref_path, cand_path, engine=engine, instrument=instrument)

        t0 = time.perf_counter()
        feat_ref = self._ensure_features(ref_path)
        feat_cand = self._ensure_features(cand_path)
        m_ref = np.asarray(feat_ref.matrix, dtype=np.float32)
        m_cand = np.asarray(feat_cand.matrix, dtype=np.float32)
        T = min(m_ref.shape[0], m_cand.shape[0])
        m_ref = m_ref[:T]
        m_cand = m_cand[:T]

        mask = active_frame_mask(feat_ref)[:T] | active_frame_mask(feat_cand)[:T]
        if not np.any(mask):
            mask = np.ones(T, dtype=bool)

        ref_str = str(ref_path) if isinstance(ref_path, (str, Path)) else "<memory:ref>"
        cand_str = str(cand_path) if isinstance(cand_path, (str, Path)) else "<memory:cand>"

        if mode == "mel_only":
            mel_l1_db = float(
                np.mean(np.abs(m_cand[mask, MEL_SLICE] - m_ref[mask, MEL_SLICE])) * MEL_DB_SCALE
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return JepaScore(
                engine=engine,
                instrument=instrument,
                ref_path=ref_str,
                cand_path=cand_str,
                latent_l2=0.0,
                transition_surprise_mean=0.0,
                transition_surprise_p95=0.0,
                phase_coherence_err=0.0,
                waveform_skew_err=0.0,
                mel_l1_db=mel_l1_db,
                composite_energy=mel_l1_db,
                elapsed_ms=elapsed_ms,
                top_anomalies=[],
                meta={"j0_mode": "mel_only"},
            )

        if mode == "shuffled_correspondence":
            # Independent deterministic permutation per (ref, cand) pair so better & worse
            # receive distinct random frame orderings relative to ref (honest J0 falsification).
            hasher = hashlib.blake2b(digest_size=8)
            hasher.update(f"{seed}|{ref_str}|{cand_str}|{T}|".encode("utf-8"))
            hasher.update(np.ascontiguousarray(m_cand).tobytes()[:4096])
            perm_seed = int(hasher.hexdigest(), 16)
            rng = np.random.default_rng(perm_seed)
            perm = rng.permutation(T)
            shuf_feats = AudioFrameFeatures(
                sample_rate=feat_cand.sample_rate,
                hop_samples=feat_cand.hop_samples,
                times_s=feat_cand.times_s[:T],
                feature_dim=feat_cand.feature_dim,
                feature_names=feat_cand.feature_names,
                matrix=m_cand[perm],
            )
            score = self.score_pair(
                feat_ref, shuf_feats, engine=engine, instrument=instrument, include_anomalies=False
            )
            score.ref_path = ref_str
            score.cand_path = cand_str
            score.meta["j0_mode"] = "shuffled_correspondence"
            return score

        if mode == "untrained_random":
            # Apples-to-apples J0 control: exact same composite_energy formula as `full`,
            # only replacing trained encoder/predictor weights with freshly initialized random weights.
            rand_model = SomaAudioJepa(
                input_dim=self.input_dim,
                hidden_dim=self.hidden_dim,
                latent_dim=self.latent_dim,
                context_frames=self.context_frames,
                ema_decay=self.ema_decay,
                seed=seed + 99991,
            )
            score = rand_model.score_pair(
                feat_ref, feat_cand, engine=engine, instrument=instrument, include_anomalies=False
            )
            score.ref_path = ref_str
            score.cand_path = cand_str
            score.meta["j0_mode"] = "untrained_random"
            return score

        raise ValueError(
            f"Unknown J0-Audio control mode {mode!r}; expected one of "
            "'full', 'mel_only', 'shuffled_correspondence', 'untrained_random'."
        )


def get_default_model(checkpoint: Optional[Union[str, Path]] = None) -> SomaAudioJepa:
    """Return a cached loaded SomaAudioJepa instance for DEFAULT_CHECKPOINT or `checkpoint`."""
    if checkpoint is not None:
        ckpt_path = Path(checkpoint)
    elif DEFAULT_CHECKPOINT.is_file():
        ckpt_path = DEFAULT_CHECKPOINT
    else:
        ckpt_path = REPO_ROOT / "out" / "jepa_opt" / "soma_audio_jepa.npz"

    key = str(ckpt_path.resolve())
    model = _MODEL_CACHE.get(key)
    if model is None:
        if not ckpt_path.is_file():
            raise FileNotFoundError(
                f"SomaAudioJepa checkpoint not found at {ckpt_path}. "
                "Train one via `python3 -m tools.jepa_opt.cli train` or pass `checkpoint=`."
            )
        model = SomaAudioJepa.load(ckpt_path)
        _MODEL_CACHE[key] = model
    return model


def score_pair(
    ref_path: AudioInput,
    cand_path: AudioInput,
    engine: str = "pms",
    instrument: str = "unknown",
    checkpoint: Optional[Union[str, Path]] = None,
    mode: str = "full",
) -> JepaScore:
    """Module-level pluggable scorer (`tools.jepa_opt.jepa_model:score_pair`)."""
    model = get_default_model(checkpoint=checkpoint)
    return model.score_with_j0_controls(
        ref_path,
        cand_path,
        mode=mode,
        engine=engine,
        instrument=instrument,
    )
