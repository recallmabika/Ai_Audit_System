"""
Alert engine: triggers alerts based on anomaly scores, fraud probabilities,
and rule-based thresholds. Stores alerts in the database.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from config.model_config import risk_config
from src.models import Alert, AlertSeverity, AlertStatus, AlertType, Transaction


class AlertEngine:
    """Evaluates transactions and creates alerts when thresholds are exceeded."""

    def __init__(self, db: Session):
        self.db = db

    def evaluate_transaction(self, transaction: Transaction) -> Optional[Alert]:
        """Evaluate a transaction and create an alert if warranted."""
        alert = None

        risk_score = transaction.risk_score or 0
        anomaly_score = transaction.anomaly_score or 0
        fraud_prob = transaction.fraud_probability or 0

        if risk_score >= risk_config.high_threshold:
            # Critical risk
            alert = Alert(
                transaction_id=transaction.id,
                alert_type=AlertType.FRAUD if fraud_prob > 0.7 else AlertType.ANOMALY,
                severity=AlertSeverity.CRITICAL,
                title=f"Critical Risk Transaction: ${float(transaction.amount):,.2f}",
                description=(
                    f"Transaction {transaction.id} flagged with risk score {risk_score:.0f}. "
                    f"Anomaly: {anomaly_score:.0f}, Fraud probability: {fraud_prob:.1%}. "
                    f"Category: {transaction.category}."
                ),
                status=AlertStatus.ACTIVE,
            )
        elif risk_score >= risk_config.medium_threshold:
            alert = Alert(
                transaction_id=transaction.id,
                alert_type=AlertType.ANOMALY,
                severity=AlertSeverity.WARNING,
                title=f"High Risk Transaction: ${float(transaction.amount):,.2f}",
                description=(
                    f"Transaction flagged with risk score {risk_score:.0f}. "
                    f"Category: {transaction.category}."
                ),
                status=AlertStatus.ACTIVE,
            )
        elif anomaly_score > 60:
            alert = Alert(
                transaction_id=transaction.id,
                alert_type=AlertType.ANOMALY,
                severity=AlertSeverity.INFO,
                title=f"Anomalous Transaction Detected: ${float(transaction.amount):,.2f}",
                description=f"Anomaly score: {anomaly_score:.0f}. Category: {transaction.category}.",
                status=AlertStatus.ACTIVE,
            )

        if alert:
            self.db.add(alert)

        return alert

    def evaluate_batch(self, transactions: list[Transaction]) -> list[Alert]:
        """Evaluate a batch of transactions, return created alerts."""
        alerts = []
        for txn in transactions:
            alert = self.evaluate_transaction(txn)
            if alert:
                alerts.append(alert)
        return alerts

    def check_threshold_rules(self, transaction: Transaction) -> Optional[Alert]:
        """Apply custom rule-based checks (e.g., amount thresholds)."""
        amount = float(transaction.amount)

        # Large transaction rule
        if abs(amount) > 50000:
            return Alert(
                transaction_id=transaction.id,
                alert_type=AlertType.THRESHOLD_EXCEEDED,
                severity=AlertSeverity.WARNING,
                title=f"Large Transaction: ${amount:,.2f}",
                description=f"Transaction exceeds $50,000 threshold. Category: {transaction.category}.",
                status=AlertStatus.ACTIVE,
            )

        # Round-number rule (potential structuring)
        if amount > 5000 and amount % 1000 == 0:
            return Alert(
                transaction_id=transaction.id,
                alert_type=AlertType.RULE_VIOLATION,
                severity=AlertSeverity.INFO,
                title=f"Round-Number Transaction: ${amount:,.2f}",
                description="Transaction amount is a round number, which may indicate structuring.",
                status=AlertStatus.ACTIVE,
            )

        return None
