"""End-to-end workflow tests: simulates a full user journey."""

import numpy as np
import pandas as pd
import pytest

from src.features.feature_engineering import engineer_features, get_feature_columns
from src.ingestion.data_validator import DataValidator
from src.ingestion.normalizer import Normalizer
from src.ml.anomaly_detector import AnomalyDetector
from src.ml.risk_scorer import RiskScorer


class TestFullWorkflow:
    """Simulates: upload file -> validate -> normalize -> features -> detect -> score."""

    def test_csv_to_risk_scores(self):
        # 1. Simulate raw CSV data
        raw = pd.DataFrame({
            "date": pd.date_range("2024-01-01", periods=200, freq="3h", tz="UTC"),
            "amt": np.concatenate([
                np.random.exponential(200, 190),
                np.random.exponential(50000, 10),  # anomalies
            ]),
            "cat": ["food"] * 50 + ["transport"] * 50 + ["shopping"] * 50 +
                   ["transfer"] * 40 + ["entertainment"] * 10,
        })

        # 2. Validate
        validator = DataValidator()
        clean, errors = validator.validate(raw)
        assert len(clean) == 200
        assert "timestamp" in clean.columns
        assert "amount" in clean.columns

        # 3. Normalize
        normalizer = Normalizer()
        normalized = normalizer.normalize(clean)
        assert normalized["category"].iloc[0] == "Food & Dining"

        # 4. Feature engineering
        featured = engineer_features(normalized)
        cols = get_feature_columns(featured)
        assert len(cols) > 5

        # 5. Anomaly detection
        X = featured[cols].fillna(0).values
        detector = AnomalyDetector("isolation_forest")
        labels, scores = detector.fit_predict(X)
        anomalies = (labels == -1).sum()
        assert anomalies > 0  # Should find some anomalies

        # 6. Risk scoring
        scorer = RiskScorer()
        featured["anomaly_score"] = scores
        result = scorer.score_dataframe(featured)

        assert "risk_score" in result.columns
        assert "risk_level" in result.columns
        assert "is_flagged" in result.columns

        # The large-amount transactions should have higher risk
        flagged = result[result["is_flagged"] == True]
        assert len(flagged) > 0

    def test_single_transaction_flow(self):
        """Test processing a single suspicious transaction."""
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=100, freq="h", tz="UTC"),
            "amount": list(np.random.exponential(100, 99)) + [999999.0],
            "category": ["Food & Dining"] * 100,
            "currency": ["USD"] * 100,
        })

        featured = engineer_features(df)
        cols = get_feature_columns(featured)
        X = featured[cols].fillna(0).values

        detector = AnomalyDetector("isolation_forest")
        labels, scores = detector.fit_predict(X)

        # The last transaction (999999) should have a high anomaly score
        assert scores[-1] > scores[:99].mean()
