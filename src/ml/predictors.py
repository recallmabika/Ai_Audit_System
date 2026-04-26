"""
Prediction orchestration: loads deployed models and runs inference
on single transactions or batches.
"""

import os
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd

from config.settings import get_settings
from src.features.feature_engineering import engineer_features, get_feature_columns
from src.ml.risk_scorer import RiskScorer

settings = get_settings()


class Predictor:
    """Loads deployed models and runs predictions."""

    def __init__(self):
        self.anomaly_model = None
        self.fraud_model = None
        self.scaler = None
        self.risk_scorer = RiskScorer()
        self._loaded = False

    def load_latest_models(self) -> bool:
        """Load the most recent model files from disk."""
        model_dir = Path(settings.MODEL_SAVE_PATH)
        if not model_dir.exists():
            return False

        # Find latest anomaly detector
        anomaly_files = sorted(model_dir.glob("anomaly_detector_*.joblib"), reverse=True)
        anomaly_files = [f for f in anomaly_files if "_scaler" not in f.name and "_meta" not in f.name]
        if anomaly_files:
            self.anomaly_model = joblib.load(anomaly_files[0])
            scaler_path = str(anomaly_files[0]).replace(".joblib", "_scaler.joblib")
            if os.path.exists(scaler_path):
                self.scaler = joblib.load(scaler_path)

        # Find latest fraud classifier
        fraud_files = sorted(model_dir.glob("fraud_classifier_*.joblib"), reverse=True)
        fraud_files = [f for f in fraud_files if "_scaler" not in f.name and "_meta" not in f.name]
        if fraud_files:
            self.fraud_model = joblib.load(fraud_files[0])
            if self.scaler is None:
                scaler_path = str(fraud_files[0]).replace(".joblib", "_scaler.joblib")
                if os.path.exists(scaler_path):
                    self.scaler = joblib.load(scaler_path)

        self._loaded = self.anomaly_model is not None or self.fraud_model is not None
        return self._loaded

    def predict_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Run predictions on a batch of transactions.
        Returns DataFrame with anomaly_score, fraud_probability, risk_score, risk_level added.
        """
        if not self._loaded:
            self.load_latest_models()

        df_feat = engineer_features(df)
        feature_cols = get_feature_columns(df_feat)
        X = df_feat[feature_cols].fillna(0).values

        if self.scaler is not None:
            X_scaled = self.scaler.transform(X)
        else:
            X_scaled = X

        # Anomaly detection
        if self.anomaly_model is not None:
            anomaly_scores = self.anomaly_model.score_samples(X_scaled)
            df_feat["anomaly_score"] = anomaly_scores
        else:
            df_feat["anomaly_score"] = 0.0

        # Fraud classification
        if self.fraud_model is not None:
            fraud_proba = self.fraud_model.predict_proba(X_scaled)
            df_feat["fraud_probability"] = fraud_proba
        else:
            df_feat["fraud_probability"] = 0.0

        # Risk scoring
        df_feat = self.risk_scorer.score_dataframe(df_feat)

        # Generate explanations
        df_feat["ai_explanation"] = df_feat.apply(self._generate_explanation, axis=1)

        return df_feat

    def predict_single(self, transaction: dict) -> dict:
        """Run prediction on a single transaction."""
        df = pd.DataFrame([transaction])
        result = self.predict_batch(df)
        row = result.iloc[0]
        return {
            "anomaly_score": float(row.get("anomaly_score", 0)),
            "fraud_probability": float(row.get("fraud_probability", 0)),
            "risk_score": float(row.get("risk_score", 0)),
            "risk_level": str(row.get("risk_level", "low")),
            "is_flagged": bool(row.get("is_flagged", False)),
            "ai_explanation": str(row.get("ai_explanation", "")),
        }

    @staticmethod
    def _generate_explanation(row: pd.Series) -> str:
        """Generate a human-readable explanation for the risk assessment."""
        reasons = []
        risk_score = row.get("risk_score", 0)

        if row.get("amount_zscore_global", 0) > 2:
            reasons.append(f"Transaction amount is unusually high (z-score: {row['amount_zscore_global']:.1f})")
        if row.get("is_unusual_time", 0) == 1:
            reasons.append("Transaction occurred during unusual hours")
        if row.get("rapid_succession", 0) == 1:
            reasons.append("Multiple rapid transactions detected in this category")
        if row.get("amount_to_avg_ratio", 0) > 3:
            reasons.append(f"Amount is {row['amount_to_avg_ratio']:.1f}x the category average")
        if row.get("anomaly_score", 0) > 70:
            reasons.append(f"Anomaly detection flagged this transaction (score: {row['anomaly_score']:.0f})")
        if row.get("fraud_probability", 0) > 0.5:
            reasons.append(f"Fraud model probability: {row['fraud_probability']:.1%}")

        if not reasons:
            if risk_score < 25:
                return "Transaction appears normal. No risk factors detected."
            reasons.append(f"Moderate risk score ({risk_score:.0f}) based on combined model output.")

        return "; ".join(reasons)
