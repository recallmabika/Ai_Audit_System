"""
Supervised fraud classification using XGBoost, LightGBM, and Random Forest.
"""

from typing import Optional

import numpy as np
from sklearn.ensemble import RandomForestClassifier

from config.model_config import fraud_config as cfg


class FraudClassifier:
    """Supervised fraud classifier with multiple algorithm support."""

    def __init__(self, algorithm: str = "xgboost"):
        self.algorithm = algorithm
        self.model = None
        self._build_model()

    def _build_model(self):
        if self.algorithm == "xgboost":
            from xgboost import XGBClassifier
            self.model = XGBClassifier(
                n_estimators=cfg.xgb_n_estimators,
                max_depth=cfg.xgb_max_depth,
                learning_rate=cfg.xgb_learning_rate,
                subsample=cfg.xgb_subsample,
                colsample_bytree=cfg.xgb_colsample_bytree,
                scale_pos_weight=cfg.xgb_scale_pos_weight,
                random_state=cfg.xgb_random_state,
                use_label_encoder=False,
                eval_metric="logloss",
                n_jobs=-1,
            )
        elif self.algorithm == "lightgbm":
            from lightgbm import LGBMClassifier
            self.model = LGBMClassifier(
                n_estimators=cfg.lgbm_n_estimators,
                max_depth=cfg.lgbm_max_depth,
                learning_rate=cfg.lgbm_learning_rate,
                num_leaves=cfg.lgbm_num_leaves,
                random_state=cfg.lgbm_random_state,
                n_jobs=-1,
                verbose=-1,
            )
        elif self.algorithm == "random_forest":
            self.model = RandomForestClassifier(
                n_estimators=cfg.rf_n_estimators,
                max_depth=cfg.rf_max_depth,
                random_state=cfg.rf_random_state,
                n_jobs=-1,
                class_weight="balanced",
            )
        else:
            raise ValueError(f"Unknown algorithm: {self.algorithm}")

    def fit(self, X: np.ndarray, y: np.ndarray) -> "FraudClassifier":
        """Train the fraud classifier."""
        self.model.fit(X, y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict fraud labels (0 = legitimate, 1 = fraud)."""
        return self.model.predict(X)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Return fraud probability for each sample."""
        proba = self.model.predict_proba(X)
        return proba[:, 1] if proba.ndim > 1 else proba

    def feature_importance(self) -> dict:
        """Return feature importance scores."""
        if hasattr(self.model, "feature_importances_"):
            return dict(enumerate(self.model.feature_importances_))
        return {}
