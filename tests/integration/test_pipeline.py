"""Integration tests for the ML training pipeline end-to-end."""

import numpy as np
import pandas as pd
import pytest

from src.features.feature_engineering import engineer_features, get_feature_columns
from src.ml.anomaly_detector import AnomalyDetector
from src.ml.fraud_classifier import FraudClassifier
from src.ml.risk_scorer import RiskScorer


class TestMLPipeline:
    """Tests the full pipeline: features -> anomaly -> fraud -> risk scoring."""

    def test_full_pipeline(self, large_sample_df):
        # Step 1: Feature engineering
        df = engineer_features(large_sample_df)
        feature_cols = get_feature_columns(df)
        assert len(feature_cols) > 5

        X = df[feature_cols].fillna(0).values

        # Step 2: Anomaly detection
        detector = AnomalyDetector("isolation_forest")
        labels, anomaly_scores = detector.fit_predict(X)
        assert len(anomaly_scores) == len(X)
        assert anomaly_scores.min() >= 0
        assert anomaly_scores.max() <= 100

        # Step 3: Fraud classification (use anomaly labels as proxy)
        y = (labels == -1).astype(int)
        if y.sum() < 2:
            y[:5] = 1  # Ensure at least some positive samples

        classifier = FraudClassifier("random_forest")
        classifier.fit(X, y)
        fraud_proba = classifier.predict_proba(X)
        assert len(fraud_proba) == len(X)
        assert all(0 <= p <= 1 for p in fraud_proba)

        # Step 4: Risk scoring
        scorer = RiskScorer()
        risk_scores = scorer.score(anomaly_scores, fraud_proba)
        assert len(risk_scores) == len(X)

        # Verify risk classification
        for score in risk_scores:
            level = scorer.classify_risk(score)
            assert level in ("low", "medium", "high", "critical")

    def test_pipeline_with_few_features(self):
        """Test pipeline works with minimal data."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=100, freq="h", tz="UTC"),
            "amount": np.random.exponential(100, 100),
            "category": ["TestCat"] * 100,
            "currency": ["USD"] * 100,
        })

        df_feat = engineer_features(df)
        cols = get_feature_columns(df_feat)
        assert len(cols) > 0

        X = df_feat[cols].fillna(0).values
        detector = AnomalyDetector("isolation_forest")
        labels, scores = detector.fit_predict(X)
        assert len(scores) == 100


class TestDataFlow:
    """Tests data flows between pipeline stages."""

    def test_feature_columns_are_numeric(self, large_sample_df):
        df = engineer_features(large_sample_df)
        cols = get_feature_columns(df)
        X = df[cols].fillna(0)
        for col in cols:
            assert X[col].dtype in [np.float64, np.int64, np.int32, np.float32], \
                f"Column {col} is not numeric: {X[col].dtype}"

    def test_risk_scorer_dataframe(self, large_sample_df):
        df = large_sample_df.copy()
        df["anomaly_score"] = np.random.uniform(0, 100, len(df))
        df["fraud_probability"] = np.random.uniform(0, 1, len(df))

        scorer = RiskScorer()
        result = scorer.score_dataframe(df)
        assert "risk_score" in result.columns
        assert "risk_level" in result.columns
        assert "is_flagged" in result.columns
        assert result["risk_level"].isin(["low", "medium", "high", "critical"]).all()
