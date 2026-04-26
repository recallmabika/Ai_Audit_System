"""
Seed the database with default admin user, sample transactions, and alerts.
Run with: python scripts/seed_data.py
"""

import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.database import Base, sync_engine, get_sync_session
from config.settings import get_settings
from src.api.dependencies import hash_password
from src.models import (
    Alert, AlertSeverity, AlertStatus, AlertType,
    AuditCheck, AuditCheckStatus, AuditCheckTrigger,
    AuditLog, RiskLevel, SystemSetting,
    Transaction, TransactionSource, TransactionStatus,
    User, UserRole,
)

settings = get_settings()

CATEGORIES = [
    "Food & Dining", "Transportation", "Entertainment", "Healthcare",
    "Shopping", "Utilities", "Subscriptions", "Insurance", "Housing",
    "Income", "Transfers", "Education", "Investments",
]

DESCRIPTIONS = [
    "Monthly subscription payment", "Grocery store purchase", "Online shopping",
    "Restaurant dinner", "Fuel station", "Electric bill", "Medical consultation",
    "Salary deposit", "ATM withdrawal", "Wire transfer", "Insurance premium",
    "Movie tickets", "Gym membership", "Software license", "Consulting fee",
    "Dividend payment", "Rental payment", "Tuition fee", "Cash deposit",
    "Refund from vendor", "Loan repayment", "Tax payment",
]


def seed():
    print("🔧 Creating tables...")
    Base.metadata.create_all(bind=sync_engine)

    db = get_sync_session()
    try:
        # ── Admin User ────────────────────────────────────────────────
        existing = db.query(User).filter(User.email == settings.ADMIN_EMAIL).first()
        if not existing:
            admin = User(
                email=settings.ADMIN_EMAIL,
                full_name=settings.ADMIN_FULL_NAME,
                password_hash=hash_password(settings.ADMIN_PASSWORD),
                role=UserRole.ADMIN,
                is_active=True,
                is_verified=True,
            )
            db.add(admin)
            print(f"✅ Admin user created: {settings.ADMIN_EMAIL}")
        else:
            admin = existing
            print(f"ℹ️  Admin user already exists: {settings.ADMIN_EMAIL}")

        # ── Auditor User ──────────────────────────────────────────────
        auditor_email = "auditor@auditsystem.com"
        if not db.query(User).filter(User.email == auditor_email).first():
            auditor = User(
                email=auditor_email,
                full_name="Jane Auditor",
                password_hash=hash_password("Auditor@123456"),
                role=UserRole.AUDITOR,
                is_active=True,
                is_verified=True,
            )
            db.add(auditor)
            print(f"✅ Auditor user created: {auditor_email}")

        # ── Viewer User ───────────────────────────────────────────────
        viewer_email = "viewer@auditsystem.com"
        if not db.query(User).filter(User.email == viewer_email).first():
            viewer = User(
                email=viewer_email,
                full_name="John Viewer",
                password_hash=hash_password("Viewer@123456"),
                role=UserRole.VIEWER,
                is_active=True,
                is_verified=True,
            )
            db.add(viewer)
            print(f"✅ Viewer user created: {viewer_email}")

        db.flush()

        # ── Sample Transactions ───────────────────────────────────────
        existing_txn_count = db.query(Transaction).count()
        if existing_txn_count < 100:
            print("📊 Generating sample transactions...")
            now = datetime.now(timezone.utc)
            for i in range(500):
                is_fraud = random.random() < 0.06
                ts = now - timedelta(
                    days=random.randint(0, 90),
                    hours=random.randint(0, 23),
                    minutes=random.randint(0, 59),
                )

                if is_fraud:
                    amount = round(random.uniform(8000, 150000), 2)
                    risk_score = round(random.uniform(55, 98), 2)
                    category = random.choice(["Transfers", "Investments", "Shopping"])
                else:
                    amount = round(random.uniform(5, 5000), 2)
                    risk_score = round(random.uniform(0, 35), 2)
                    category = random.choice(CATEGORIES)

                risk_level = (
                    RiskLevel.CRITICAL if risk_score >= 75
                    else RiskLevel.HIGH if risk_score >= 50
                    else RiskLevel.MEDIUM if risk_score >= 25
                    else RiskLevel.LOW
                )

                txn = Transaction(
                    user_id=admin.id,
                    timestamp=ts,
                    amount=amount,
                    currency="USD",
                    category=category,
                    description=random.choice(DESCRIPTIONS),
                    source=TransactionSource.SAMPLE,
                    risk_score=risk_score,
                    risk_level=risk_level,
                    anomaly_score=round(random.uniform(0, risk_score * 1.3), 2),
                    fraud_probability=round(min(risk_score / 100 * random.uniform(0.6, 1.4), 1.0), 4),
                    is_flagged=risk_score >= 50,
                    ai_explanation=(
                        "Anomalous amount and pattern detected." if is_fraud
                        else "Transaction appears normal."
                    ),
                )
                db.add(txn)

            print(f"✅ 500 sample transactions created")
        else:
            print(f"ℹ️  {existing_txn_count} transactions already exist, skipping seed")

        db.flush()

        # ── Sample Alerts ─────────────────────────────────────────────
        if db.query(Alert).count() == 0:
            flagged = db.query(Transaction).filter(Transaction.is_flagged == True).limit(20).all()
            for txn in flagged:
                severity = (
                    AlertSeverity.CRITICAL if (txn.risk_score or 0) >= 75
                    else AlertSeverity.WARNING if (txn.risk_score or 0) >= 50
                    else AlertSeverity.INFO
                )
                alert = Alert(
                    transaction_id=txn.id,
                    alert_type=AlertType.ANOMALY if random.random() > 0.3 else AlertType.FRAUD,
                    severity=severity,
                    title=f"{'Critical' if severity == AlertSeverity.CRITICAL else 'Suspicious'} Transaction: ${float(txn.amount):,.2f}",
                    description=f"Risk score: {txn.risk_score:.0f}. Category: {txn.category}.",
                    status=random.choice([AlertStatus.ACTIVE, AlertStatus.ACTIVE, AlertStatus.ACKNOWLEDGED]),
                )
                db.add(alert)
            print(f"✅ {len(flagged)} alerts created")

        # ── Sample Audit Check ────────────────────────────────────────
        if db.query(AuditCheck).count() == 0:
            check = AuditCheck(
                transactions_checked=500,
                transactions_flagged=30,
                transactions_new=500,
                duration_ms=245,
                status=AuditCheckStatus.WARNING,
                triggered_by=AuditCheckTrigger.MANUAL,
                details={"initial_seed": True},
            )
            db.add(check)
            print("✅ Initial audit check created")

        # ── System Settings ───────────────────────────────────────────
        if db.query(SystemSetting).count() == 0:
            defaults = [
                ("risk_threshold_high", {"value": 75}, "Threshold for critical risk classification"),
                ("risk_threshold_medium", {"value": 50}, "Threshold for high risk classification"),
                ("risk_threshold_low", {"value": 25}, "Threshold for medium risk classification"),
                ("alert_email_enabled", {"value": False}, "Send email alerts on critical findings"),
                ("auto_retrain_days", {"value": 30}, "Days between automatic model retraining"),
                ("max_upload_rows", {"value": 50000}, "Maximum rows per file upload"),
            ]
            for key, value, desc in defaults:
                db.add(SystemSetting(key=key, value=value, description=desc))
            print("✅ Default system settings created")

        # ── Audit Logs ────────────────────────────────────────────────
        db.add(AuditLog(user_id=admin.id, action="SYSTEM_SEED", entity_type="system",
                       new_values={"seeded": True}))

        db.commit()
        print("\n🎉 Database seeded successfully!")
        print(f"   Admin: {settings.ADMIN_EMAIL} / {settings.ADMIN_PASSWORD}")
        print(f"   Auditor: auditor@auditsystem.com / Auditor@123456")
        print(f"   Viewer: viewer@auditsystem.com / Viewer@123456")

    except Exception as e:
        db.rollback()
        print(f"\n❌ Seeding failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
