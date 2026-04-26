"""Unit tests for ML models: anomaly detector, fraud classifier, risk scorer."""

import numpy as np
import pytest

from src.ml.anomaly_detector import AnomalyDetector
from src.ml.fraud_classifier import FraudClassifier
from src.ml.risk_scorer import RiskScorer


class TestAnomalyDetector:
    def test_isolation_forest_fit_predict(self):
        np.random.seed(42)
        X = np.random.randn(200, 5)
        # Inject anomalies
        X[-10:] = X[-10:] * 10

        detector = AnomalyDetector("isolation_forest")
        labels, scores = detector.fit_predict(X)

        assert len(labels) == 200
        assert len(scores) == 200
        assert set(np.unique(labels)).issubset({-1, 1})
        assert scores.min() >= 0
        assert scores.max() <= 100

    def test_lof_fit_predict(self):
        np.random.seed(42)
        X = np.random.randn(100, 3)

        detector = AnomalyDetector("lof")
        labels, scores = detector.fit_predict(X)
        assert len(labels) == 100

    def test_invalid_algorithm_raises(self):
        with pytest.raises(ValueError):
            AnomalyDetector("invalid_algo")


class TestFraudClassifier:
    def test_xgboost_train_predict(self):
        np.random.seed(42)
        X = np.random.randn(200, 5)
        y = np.random.choice([0, 1], 200, p=[0.9, 0.1])

        clf = FraudClassifier("xgboost")
        clf.fit(X, y)
        preds = clf.predict(X)
        proba = clf.predict_proba(X)

        assert len(preds) == 200
        assert len(proba) == 200
        assert all(p in [0, 1] for p in preds)
        assert all(0 <= p <= 1 for p in proba)

    def test_random_forest(self):
        np.random.seed(42)
        X = np.random.randn(100, 4)
        y = np.random.choice([0, 1], 100)

        clf = FraudClassifier("random_forest")
        clf.fit(X, y)
        assert len(clf.predict(X)) == 100

    def test_feature_importance(self):
        np.random.seed(42)
        X = np.random.randn(100, 4)
        y = np.random.choice([0, 1], 100)

        clf = FraudClassifier("random_forest")
        clf.fit(X, y)
        importance = clf.feature_importance()
        assert len(importance) > 0


class TestRiskScorer:
    def setup_method(self):
        self.scorer = RiskScorer()

    def test_score_both(self):
        anomaly = np.array([20, 60, 90])
        fraud = np.array([0.1, 0.5, 0.9])
        scores = self.scorer.score(anomaly, fraud)
        assert len(scores) == 3
        assert all(0 <= s <= 100 for s in scores)

    def test_score_anomaly_only(self):
        anomaly = np.array([10, 50, 80])
        scores = self.scorer.score(anomaly_scores=anomaly)
        assert len(scores) == 3

    def test_classify_risk(self):
        assert RiskScorer.classify_risk(10) == "low"
        assert RiskScorer.classify_risk(30) == "medium"
        assert RiskScorer.classify_risk(60) == "high"
        assert RiskScorer.classify_risk(80) == "critical"

    def test_empty_input(self):
        scores = self.scorer.score()
        assert len(scores) == 0
