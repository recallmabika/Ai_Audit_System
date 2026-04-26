"""
ML model hyperparameters and training configuration.
Centralizes all model-related settings for easy tuning.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AnomalyDetectorConfig:
    """Isolation Forest and LOF hyperparameters."""
    contamination: float = 0.05
    n_estimators: int = 200
    max_samples: str = "auto"
    max_features: float = 1.0
    random_state: int = 42
    # LOF
    lof_n_neighbors: int = 20
    lof_contamination: float = 0.05


@dataclass
class FraudClassifierConfig:
    """XGBoost, LightGBM, Random Forest hyperparameters."""
    # XGBoost
    xgb_n_estimators: int = 300
    xgb_max_depth: int = 6
    xgb_learning_rate: float = 0.1
    xgb_subsample: float = 0.8
    xgb_colsample_bytree: float = 0.8
    xgb_scale_pos_weight: float = 10.0
    xgb_random_state: int = 42
    # LightGBM
    lgbm_n_estimators: int = 300
    lgbm_max_depth: int = 6
    lgbm_learning_rate: float = 0.1
    lgbm_num_leaves: int = 31
    lgbm_random_state: int = 42
    # Random Forest
    rf_n_estimators: int = 200
    rf_max_depth: int = 10
    rf_random_state: int = 42


@dataclass
class RiskScorerConfig:
    """Risk scoring thresholds."""
    low_threshold: float = 25.0
    medium_threshold: float = 50.0
    high_threshold: float = 75.0
    anomaly_weight: float = 0.4
    fraud_weight: float = 0.6


@dataclass
class TrainingConfig:
    """General training pipeline configuration."""
    test_size: float = 0.2
    cv_folds: int = 5
    use_smote: bool = True
    smote_random_state: int = 42
    optuna_n_trials: int = 50
    early_stopping_rounds: int = 10


@dataclass
class FeatureConfig:
    """Feature engineering parameters."""
    rolling_windows: list[int] = field(default_factory=lambda: [7, 14, 30])
    frequency_windows_hours: list[int] = field(default_factory=lambda: [24, 168, 720])
    zscore_threshold: float = 3.0
    unusual_hour_start: int = 22
    unusual_hour_end: int = 6
    rapid_succession_minutes: int = 5


# Singleton instances
anomaly_config = AnomalyDetectorConfig()
fraud_config = FraudClassifierConfig()
risk_config = RiskScorerConfig()
training_config = TrainingConfig()
feature_config = FeatureConfig()
