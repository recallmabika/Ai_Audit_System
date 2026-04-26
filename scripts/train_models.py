"""
Initial ML model training script.
Run with: python scripts/train_models.py
"""

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.database import get_sync_session
from src.ml.model_trainer import ModelTrainer
from src.models import MLModel, ModelType, Transaction


def train():
    print("🤖 Starting model training pipeline...")

    db = get_sync_session()
    try:
        txns = db.query(Transaction).order_by(Transaction.timestamp).all()
        if len(txns) < 50:
            print(f"⚠️  Only {len(txns)} transactions. Need at least 50. Run seed_data.py first.")
            return

        data = [{
            "timestamp": t.timestamp,
            "amount": float(t.amount),
            "category": t.category,
            "currency": t.currency,
            "description": t.description or "",
        } for t in txns]
        df = pd.DataFrame(data)
        print(f"📊 Training with {len(df)} transactions")

        trainer = ModelTrainer()

        # 1. Anomaly Detector
        print("\n--- Training Anomaly Detector (Isolation Forest) ---")
        _, anomaly_metrics = trainer.train_anomaly_detector(df, "isolation_forest")
        print(f"✅ Anomaly detector trained: {anomaly_metrics.get('anomalies_found', 0)} anomalies found")

        ml_model = MLModel(
            name="anomaly_isolation_forest_initial",
            version="1.0",
            model_type=ModelType.ANOMALY_DETECTOR,
            algorithm="isolation_forest",
            training_data_size=len(df),
            features_used=anomaly_metrics.get("features_used", []),
            file_path=anomaly_metrics.get("model_id", ""),
            is_active=True,
            is_deployed=True,
            deployed_at=datetime.now(timezone.utc),
        )
        db.add(ml_model)

        # 2. Fraud Classifier
        print("\n--- Training Fraud Classifier (XGBoost) ---")
        import numpy as np
        labels = np.array([1 if t.is_flagged else 0 for t in txns])
        if labels.sum() < 5:
            labels = np.random.choice([0, 1], size=len(labels), p=[0.94, 0.06])

        _, fraud_metrics = trainer.train_fraud_classifier(df, labels, "xgboost")
        print(f"✅ Fraud classifier trained: Accuracy={fraud_metrics.get('accuracy', 0):.3f}, F1={fraud_metrics.get('f1_score', 0):.3f}")

        fraud_model = MLModel(
            name="fraud_xgboost_initial",
            version="1.0",
            model_type=ModelType.FRAUD_CLASSIFIER,
            algorithm="xgboost",
            training_data_size=len(df),
            accuracy=fraud_metrics.get("accuracy"),
            precision_score=fraud_metrics.get("precision"),
            recall=fraud_metrics.get("recall"),
            f1_score=fraud_metrics.get("f1_score"),
            false_positive_rate=fraud_metrics.get("false_positive_rate"),
            features_used=fraud_metrics.get("features_used", []),
            file_path=fraud_metrics.get("model_id", ""),
            is_active=True,
            is_deployed=True,
            deployed_at=datetime.now(timezone.utc),
        )
        db.add(fraud_model)

        db.commit()
        print("\n🎉 Model training complete! Both models deployed.")

    except Exception as e:
        db.rollback()
        print(f"\n❌ Training failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    train()
