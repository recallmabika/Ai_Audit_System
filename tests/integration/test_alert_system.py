"""Integration tests for alert system and database interactions."""

import pytest
from src.ml.risk_scorer import RiskScorer
from src.ml.model_evaluator import evaluate_model
import numpy as np


class TestAlertSystem:
    """Test the alert evaluation logic without DB dependency."""

    def test_critical_risk_triggers_alert_logic(self):
        """Verify risk scores above threshold would generate critical alerts."""
        scorer = RiskScorer()
        # Simulate high anomaly + high fraud
        scores = scorer.score(
            anomaly_scores=np.array([95.0]),
            fraud_probabilities=np.array([0.92]),
        )
        level = scorer.classify_risk(scores[0])
        assert level == "critical"
        assert scores[0] >= 75

    def test_low_risk_no_alert(self):
        scorer = RiskScorer()
        scores = scorer.score(
            anomaly_scores=np.array([10.0]),
            fraud_probabilities=np.array([0.05]),
        )
        level = scorer.classify_risk(scores[0])
        assert level == "low"

    def test_batch_scoring_mixed(self):
        scorer = RiskScorer()
        anomaly = np.array([10, 30, 55, 80, 95])
        fraud = np.array([0.02, 0.15, 0.45, 0.72, 0.95])
        scores = scorer.score(anomaly, fraud)
        levels = [scorer.classify_risk(s) for s in scores]

        assert levels[0] == "low"
        assert levels[-1] == "critical"
        assert len(set(levels)) > 1  # Should have variety


class TestModelEvaluator:
    def test_evaluate_binary_classifier(self):
        y_true = np.array([0, 0, 0, 1, 1, 1, 0, 1, 0, 1])
        y_pred = np.array([0, 0, 1, 1, 1, 0, 0, 1, 0, 1])
        y_proba = np.array([0.1, 0.2, 0.6, 0.8, 0.9, 0.3, 0.1, 0.85, 0.15, 0.75])

        metrics = evaluate_model(y_true, y_pred, y_proba)

        assert "accuracy" in metrics
        assert "precision" in metrics
        assert "recall" in metrics
        assert "f1_score" in metrics
        assert "roc_auc" in metrics
        assert 0 <= metrics["accuracy"] <= 1
        assert 0 <= metrics["precision"] <= 1
        assert metrics["true_positives"] >= 0
        assert metrics["false_positives"] >= 0

    def test_evaluate_perfect_classifier(self):
        y_true = np.array([0, 0, 1, 1])
        y_pred = np.array([0, 0, 1, 1])

        metrics = evaluate_model(y_true, y_pred)
        assert metrics["accuracy"] == 1.0
        assert metrics["f1_score"] == 1.0
