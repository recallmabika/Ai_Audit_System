"""
Unsupervised anomaly detection using Isolation Forest and Local Outlier Factor.
"""

from typing import Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor

from config.model_config import anomaly_config as cfg


class AnomalyDetector:
    """Unsupervised anomaly detection on financial transactions."""

    def __init__(self, algorithm: str = "isolation_forest"):
        self.algorithm = algorithm
        self.model = None
        self._build_model()

    def _build_model(self):
        if self.algorithm == "isolation_forest":
            self.model = IsolationForest(
                contamination=cfg.contamination,
                n_estimators=cfg.n_estimators,
                max_samples=cfg.max_samples,
                max_features=cfg.max_features,
                random_state=cfg.random_state,
                n_jobs=-1,
            )
        elif self.algorithm == "lof":
            self.model = LocalOutlierFactor(
                n_neighbors=cfg.lof_n_neighbors,
                contamination=cfg.lof_contamination,
                novelty=True,
                n_jobs=-1,
            )
        else:
            raise ValueError(f"Unknown algorithm: {self.algorithm}")

    def fit(self, X: np.ndarray) -> "AnomalyDetector":
        """Train the anomaly detector."""
        self.model.fit(X)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict anomaly labels. Returns 1 for normal, -1 for anomaly."""
        return self.model.predict(X)

    def score_samples(self, X: np.ndarray) -> np.ndarray:
        """
        Return anomaly scores. Lower = more anomalous.
        Normalized to 0-100 range where higher = more anomalous.
        """
        if self.algorithm == "isolation_forest":
            raw_scores = self.model.score_samples(X)
        elif self.algorithm == "lof":
            raw_scores = self.model.score_samples(X)
        else:
            raw_scores = np.zeros(len(X))

        # Normalize: raw scores are negative (more negative = more anomalous)
        min_score = raw_scores.min()
        max_score = raw_scores.max()
        if max_score - min_score > 0:
            normalized = (max_score - raw_scores) / (max_score - min_score) * 100
        else:
            normalized = np.full(len(raw_scores), 50.0)

        return normalized

    def fit_predict(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Fit and return (labels, scores)."""
        self.fit(X)
        labels = self.predict(X)
        scores = self.score_samples(X)
        return labels, scores
