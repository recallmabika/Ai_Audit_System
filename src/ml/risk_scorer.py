"""
Risk scoring engine: combines anomaly scores and fraud probabilities
into a single 0-100 risk score with risk level classification.
"""

import numpy as np
import pandas as pd

from config.model_config import risk_config as cfg


class RiskScorer:
    """Scores and ranks each transaction on a 0-100 risk scale."""

    def __init__(self):
        self.anomaly_weight = cfg.anomaly_weight
        self.fraud_weight = cfg.fraud_weight

    def score(
        self,
        anomaly_scores: np.ndarray | None = None,
        fraud_probabilities: np.ndarray | None = None,
    ) -> np.ndarray:
        """
        Compute composite risk score (0-100).
        Handles cases where only one model's output is available.
        """
        n = max(
            len(anomaly_scores) if anomaly_scores is not None else 0,
            len(fraud_probabilities) if fraud_probabilities is not None else 0,
        )
        if n == 0:
            return np.array([])

        scores = np.zeros(n)

        if anomaly_scores is not None and fraud_probabilities is not None:
            # Both available: weighted combination
            scores = (
                self.anomaly_weight * np.clip(anomaly_scores, 0, 100)
                + self.fraud_weight * np.clip(fraud_probabilities * 100, 0, 100)
            )
        elif anomaly_scores is not None:
            scores = np.clip(anomaly_scores, 0, 100)
        elif fraud_probabilities is not None:
            scores = np.clip(fraud_probabilities * 100, 0, 100)

        return np.round(scores, 2)

    @staticmethod
    def classify_risk(score: float) -> str:
        """Classify a risk score into a risk level."""
        if score >= cfg.high_threshold:
            return "critical"
        elif score >= cfg.medium_threshold:
            return "high"
        elif score >= cfg.low_threshold:
            return "medium"
        return "low"

    def score_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add risk_score and risk_level columns to a DataFrame.
        Expects 'anomaly_score' and/or 'fraud_probability' columns.
        """
        df = df.copy()
        anomaly = df.get("anomaly_score", pd.Series(dtype=float)).values if "anomaly_score" in df.columns else None
        fraud = df.get("fraud_probability", pd.Series(dtype=float)).values if "fraud_probability" in df.columns else None

        df["risk_score"] = self.score(anomaly, fraud)
        df["risk_level"] = df["risk_score"].apply(self.classify_risk)
        df["is_flagged"] = df["risk_score"] >= cfg.medium_threshold
        return df
