"""Model Training page: train, evaluate, and deploy ML models."""

import uuid
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from sqlalchemy import func, select

from config.database import get_sync_session
from src.dashboard.auth import get_current_user_id, get_current_user_role
from src.models import MLModel, ModelType, Transaction


def render():
    st.markdown("# 🤖 Model Training")

    db = get_sync_session()
    try:
        # Current model status
        st.markdown("### Deployed Models")
        deployed = db.execute(select(MLModel).where(MLModel.is_deployed == True)).scalars().all()

        if deployed:
            for m in deployed:
                with st.container():
                    mc1, mc2, mc3, mc4 = st.columns(4)
                    mc1.metric("Model", m.name[:30])
                    mc2.metric("Algorithm", m.algorithm)
                    mc3.metric("F1 Score", f"{m.f1_score:.3f}" if m.f1_score else "—")
                    mc4.metric("Accuracy", f"{m.accuracy:.3f}" if m.accuracy else "—")
        else:
            st.warning("No models deployed. Train and deploy a model below.")

        st.markdown("---")

        # Train new model
        role = get_current_user_role()
        if role in ("admin", "auditor"):
            st.markdown("### Train New Model")

            tc1, tc2 = st.columns(2)
            with tc1:
                model_type = st.selectbox("Model Type", ["anomaly_detector", "fraud_classifier"])
            with tc2:
                if model_type == "anomaly_detector":
                    algorithm = st.selectbox("Algorithm", ["isolation_forest", "lof"])
                else:
                    algorithm = st.selectbox("Algorithm", ["xgboost", "lightgbm", "random_forest"])

            total_txn = db.execute(select(func.count(Transaction.id))).scalar() or 0
            st.info(f"Training data: {total_txn:,} transactions available")

            if st.button("🚀 Start Training", type="primary"):
                if total_txn < 50:
                    st.error("Need at least 50 transactions to train a model. Generate sample data first.")
                else:
                    with st.spinner("Training model... This may take a minute."):
                        try:
                            # Fetch data
                            txns = db.execute(select(Transaction).order_by(Transaction.timestamp)).scalars().all()
                            data = [{
                                "timestamp": t.timestamp, "amount": float(t.amount),
                                "category": t.category, "currency": t.currency,
                                "description": t.description or "",
                            } for t in txns]
                            df = pd.DataFrame(data)

                            from src.ml.model_trainer import ModelTrainer
                            trainer = ModelTrainer()

                            if model_type == "anomaly_detector":
                                model, metrics = trainer.train_anomaly_detector(df, algorithm)
                                # Save to DB
                                ml_model = MLModel(
                                    name=f"anomaly_{algorithm}_{datetime.now().strftime('%Y%m%d')}",
                                    version="1.0",
                                    model_type=ModelType.ANOMALY_DETECTOR,
                                    algorithm=algorithm,
                                    training_data_size=len(df),
                                    accuracy=metrics.get("contamination_actual"),
                                    f1_score=None,
                                    file_path=metrics.get("model_id", ""),
                                    features_used=metrics.get("features_used", []),
                                    trained_by=uuid.UUID(get_current_user_id()) if get_current_user_id() else None,
                                )
                                db.add(ml_model)
                                db.commit()
                                st.success(f"✅ Anomaly detector trained! Found {metrics.get('anomalies_found', 0)} anomalies.")
                            else:
                                # For supervised, use is_flagged as labels
                                labels = pd.Series([1 if t.is_flagged else 0 for t in txns]).values
                                import numpy as np
                                if labels.sum() < 5:
                                    st.warning("Not enough flagged transactions for supervised training. Using synthetic labels.")
                                    labels = np.random.choice([0, 1], size=len(labels), p=[0.95, 0.05])

                                model, metrics = trainer.train_fraud_classifier(df, labels, algorithm)
                                ml_model = MLModel(
                                    name=f"fraud_{algorithm}_{datetime.now().strftime('%Y%m%d')}",
                                    version="1.0",
                                    model_type=ModelType.FRAUD_CLASSIFIER,
                                    algorithm=algorithm,
                                    training_data_size=len(df),
                                    accuracy=metrics.get("accuracy"),
                                    precision_score=metrics.get("precision"),
                                    recall=metrics.get("recall"),
                                    f1_score=metrics.get("f1_score"),
                                    false_positive_rate=metrics.get("false_positive_rate"),
                                    file_path=metrics.get("model_id", ""),
                                    features_used=metrics.get("features_used", []),
                                    trained_by=uuid.UUID(get_current_user_id()) if get_current_user_id() else None,
                                )
                                db.add(ml_model)
                                db.commit()
                                st.success(f"✅ Fraud classifier trained! Accuracy: {metrics.get('accuracy', 0):.3f}, F1: {metrics.get('f1_score', 0):.3f}")

                            st.json(metrics)

                        except Exception as e:
                            st.error(f"Training failed: {e}")

        # All models list
        st.markdown("---")
        st.markdown("### All Models")
        all_models = db.execute(select(MLModel).order_by(MLModel.created_at.desc())).scalars().all()
        if all_models:
            data = [{
                "Name": m.name,
                "Type": m.model_type.value,
                "Algorithm": m.algorithm,
                "Training Size": m.training_data_size,
                "Accuracy": f"{m.accuracy:.3f}" if m.accuracy else "—",
                "F1": f"{m.f1_score:.3f}" if m.f1_score else "—",
                "Deployed": "✅" if m.is_deployed else "—",
                "Date": m.created_at.strftime("%Y-%m-%d"),
            } for m in all_models]
            st.dataframe(pd.DataFrame(data), use_container_width=True)

            # Deploy button
            if role in ("admin", "auditor"):
                model_options = {f"{m.name} ({m.algorithm})": m for m in all_models if not m.is_deployed}
                if model_options:
                    selected = st.selectbox("Select model to deploy", list(model_options.keys()))
                    if st.button("🚀 Deploy Selected Model"):
                        model = model_options[selected]
                        # Deactivate others of same type
                        for m in all_models:
                            if m.model_type == model.model_type and m.is_deployed:
                                m.is_deployed = False
                                m.is_active = False
                        model.is_deployed = True
                        model.is_active = True
                        model.deployed_at = datetime.now(timezone.utc)
                        db.commit()
                        st.success(f"Model '{model.name}' deployed!")
                        st.rerun()
        else:
            st.info("No models trained yet.")
    finally:
        db.close()
