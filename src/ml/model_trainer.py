"""
Training pipeline: data prep, SMOTE, cross-validation, hyperparameter tuning,
model evaluation, and saving. Orchestrates the full training workflow.
"""

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.preprocessing import StandardScaler

from config.model_config import training_config as cfg
from config.settings import get_settings
from src.features.feature_engineering import engineer_features, get_feature_columns
from src.ml.anomaly_detector import AnomalyDetector
from src.ml.fraud_classifier import FraudClassifier
from src.ml.model_evaluator import evaluate_model
from src.ml.risk_scorer import RiskScorer

settings = get_settings()


class ModelTrainer:
    """Orchestrates the full ML training pipeline."""

    def __init__(self):
        self.scaler = StandardScaler()
        self.feature_columns: list[str] = []
        self.training_results: dict[str, Any] = {}

    def train_anomaly_detector(
        self,
        df: pd.DataFrame,
        algorithm: str = "isolation_forest",
    ) -> tuple[AnomalyDetector, dict]:
        """
        Train an unsupervised anomaly detection model.
        Returns (model, metrics_dict).
        """
        # Feature engineering
        df_feat = engineer_features(df)
        self.feature_columns = get_feature_columns(df_feat)
        X = df_feat[self.feature_columns].fillna(0).values

        # Scale
        X_scaled = self.scaler.fit_transform(X)

        # Train
        detector = AnomalyDetector(algorithm=algorithm)
        labels, scores = detector.fit_predict(X_scaled)

        # Metrics (unsupervised — use contamination as proxy)
        n_anomalies = (labels == -1).sum()
        contamination_actual = n_anomalies / len(labels) if len(labels) > 0 else 0

        metrics = {
            "algorithm": algorithm,
            "training_samples": len(X),
            "anomalies_found": int(n_anomalies),
            "contamination_actual": round(contamination_actual, 4),
            "mean_anomaly_score": round(float(scores.mean()), 4),
            "features_used": self.feature_columns,
        }

        # Save
        model_id = self._save_model(detector, "anomaly_detector", algorithm, metrics)
        metrics["model_id"] = model_id

        return detector, metrics

    def train_fraud_classifier(
        self,
        df: pd.DataFrame,
        labels: np.ndarray,
        algorithm: str = "xgboost",
    ) -> tuple[FraudClassifier, dict]:
        """
        Train a supervised fraud classification model.
        labels: binary array (0=legitimate, 1=fraud).
        Returns (model, metrics_dict).
        """
        # Feature engineering
        df_feat = engineer_features(df)
        self.feature_columns = get_feature_columns(df_feat)
        X = df_feat[self.feature_columns].fillna(0).values
        y = labels

        # Scale
        X_scaled = self.scaler.fit_transform(X)

        # Handle class imbalance with SMOTE
        if cfg.use_smote:
            try:
                from imblearn.over_sampling import SMOTE
                smote = SMOTE(random_state=cfg.smote_random_state)
                X_scaled, y = smote.fit_resample(X_scaled, y)
            except Exception:
                pass  # Fall back to no SMOTE

        # Time-based split
        split_idx = int(len(X_scaled) * (1 - cfg.test_size))
        X_train, X_test = X_scaled[:split_idx], X_scaled[split_idx:]
        y_train, y_test = y[:split_idx], y[split_idx:]

        # Train
        classifier = FraudClassifier(algorithm=algorithm)
        classifier.fit(X_train, y_train)

        # Evaluate
        y_pred = classifier.predict(X_test)
        y_proba = classifier.predict_proba(X_test)
        metrics = evaluate_model(y_test, y_pred, y_proba)
        metrics["algorithm"] = algorithm
        metrics["training_samples"] = len(X_train)
        metrics["test_samples"] = len(X_test)
        metrics["features_used"] = self.feature_columns

        # Cross-validation
        try:
            tscv = TimeSeriesSplit(n_splits=cfg.cv_folds)
            cv_scores = cross_val_score(classifier.model, X_scaled, y, cv=tscv, scoring="f1")
            metrics["cv_f1_mean"] = round(float(cv_scores.mean()), 4)
            metrics["cv_f1_std"] = round(float(cv_scores.std()), 4)
        except Exception:
            metrics["cv_f1_mean"] = None
            metrics["cv_f1_std"] = None

        # Save
        model_id = self._save_model(classifier, "fraud_classifier", algorithm, metrics)
        metrics["model_id"] = model_id

        return classifier, metrics

    def _save_model(
        self,
        model: Any,
        model_type: str,
        algorithm: str,
        metrics: dict,
    ) -> str:
        """Save model and scaler to disk, return file path."""
        save_dir = Path(settings.MODEL_SAVE_PATH)
        save_dir.mkdir(parents=True, exist_ok=True)

        model_id = str(uuid.uuid4())[:8]
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"{model_type}_{algorithm}_{timestamp}_{model_id}"

        # Save model
        model_path = save_dir / f"{filename}.joblib"
        joblib.dump(model, model_path)

        # Save scaler
        scaler_path = save_dir / f"{filename}_scaler.joblib"
        joblib.dump(self.scaler, scaler_path)

        # Save metadata
        meta_path = save_dir / f"{filename}_meta.json"
        meta = {
            "model_id": model_id,
            "model_type": model_type,
            "algorithm": algorithm,
            "features": self.feature_columns,
            "metrics": {k: v for k, v in metrics.items() if k != "features_used"},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        with open(meta_path, "w") as f:
            json.dump(meta, f, indent=2, default=str)

        return str(model_path)

    @staticmethod
    def load_model(path: str) -> Any:
        """Load a saved model from disk."""
        return joblib.load(path)
