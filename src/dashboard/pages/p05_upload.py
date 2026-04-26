"""Upload page: file upload, manual entry, and sample data generation."""

import io
import random
import uuid
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st
from sqlalchemy import func, select

from config.database import get_sync_session
from src.dashboard.auth import get_current_user_id
from src.models import (
    AuditLog, RiskLevel, Transaction, TransactionSource, TransactionStatus,
)


SAMPLE_CATEGORIES = [
    "Food & Dining", "Transportation", "Entertainment", "Healthcare",
    "Shopping", "Utilities", "Subscriptions", "Insurance", "Housing",
    "Income", "Transfers", "Education", "Investments",
]

SAMPLE_DESCRIPTIONS = [
    "Monthly subscription payment", "Grocery store purchase", "Online shopping order",
    "Restaurant dinner", "Fuel station", "Electric bill", "Medical consultation",
    "Salary deposit", "ATM withdrawal", "Wire transfer", "Insurance premium",
    "Movie tickets", "Gym membership", "Software license", "Consulting fee",
    "Dividend payment", "Rental payment", "Tuition fee", "Tax payment",
    "Refund from vendor", "Cash deposit", "Loan repayment",
]


def render():
    st.markdown("# 📤 Upload Data")

    tab1, tab2, tab3 = st.tabs(["📁 File Upload", "✏️ Manual Entry", "🎲 Generate Sample Data"])

    db = get_sync_session()
    user_id = get_current_user_id()

    try:
        with tab1:
            st.markdown("Upload transaction data from CSV or Excel files.")
            st.markdown("**Required columns:** `timestamp` (or `date`), `amount`, `category`")
            st.markdown("**Optional columns:** `currency`, `description`, `external_id`, `sub_category`")

            uploaded_file = st.file_uploader("Choose a file", type=["csv", "xlsx", "xls"])

            if uploaded_file:
                try:
                    if uploaded_file.name.endswith(".csv"):
                        df = pd.read_csv(uploaded_file)
                    else:
                        df = pd.read_excel(uploaded_file)

                    st.markdown(f"**Preview:** {len(df)} rows, {len(df.columns)} columns")
                    st.dataframe(df.head(10), use_container_width=True)

                    if st.button("📤 Upload Transactions", type="primary"):
                        # Normalize columns
                        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
                        aliases = {"date": "timestamp", "amt": "amount", "cat": "category"}
                        df.rename(columns={k: v for k, v in aliases.items() if k in df.columns}, inplace=True)

                        created = 0
                        errors = []
                        for idx, row in df.iterrows():
                            try:
                                ts = pd.to_datetime(row.get("timestamp", row.get("date")), utc=True)
                                txn = Transaction(
                                    user_id=uuid.UUID(user_id) if user_id else uuid.uuid4(),
                                    timestamp=ts,
                                    amount=float(row.get("amount", 0)),
                                    currency=str(row.get("currency", "USD")),
                                    category=str(row.get("category", "Uncategorized")),
                                    sub_category=str(row.get("sub_category", "")) or None,
                                    description=str(row.get("description", "")) or None,
                                    external_id=str(row.get("external_id", "")) or None,
                                    source=TransactionSource.CSV_UPLOAD if uploaded_file.name.endswith(".csv") else TransactionSource.EXCEL_UPLOAD,
                                    source_file=uploaded_file.name,
                                )
                                db.add(txn)
                                created += 1
                            except Exception as e:
                                errors.append(f"Row {idx}: {e}")

                        db.add(AuditLog(
                            user_id=uuid.UUID(user_id) if user_id else None,
                            action="UPLOAD_TRANSACTIONS",
                            entity_type="transaction",
                            new_values={"file": uploaded_file.name, "count": created},
                        ))
                        db.commit()
                        st.success(f"✅ Uploaded {created} transactions!")
                        if errors:
                            with st.expander(f"⚠️ {len(errors)} errors"):
                                for e in errors[:20]:
                                    st.text(e)
                except Exception as e:
                    st.error(f"Error reading file: {e}")

        with tab2:
            st.markdown("### Add a Single Transaction")
            with st.form("manual_txn"):
                mc1, mc2 = st.columns(2)
                with mc1:
                    amount = st.number_input("Amount", step=0.01)
                    category = st.selectbox("Category", SAMPLE_CATEGORIES)
                    currency = st.selectbox("Currency", ["USD", "EUR", "GBP", "ZAR", "ZWL"])
                with mc2:
                    ts = st.date_input("Date")
                    description = st.text_input("Description")
                    external_id = st.text_input("External ID (optional)")

                if st.form_submit_button("Add Transaction", type="primary"):
                    txn = Transaction(
                        user_id=uuid.UUID(user_id) if user_id else uuid.uuid4(),
                        timestamp=datetime.combine(ts, datetime.min.time()).replace(tzinfo=timezone.utc),
                        amount=amount,
                        currency=currency,
                        category=category,
                        description=description or None,
                        external_id=external_id or None,
                        source=TransactionSource.MANUAL,
                    )
                    db.add(txn)
                    db.commit()
                    st.success("Transaction added!")

        with tab3:
            st.markdown("### Generate Sample Transaction Data")
            st.markdown("Generate realistic synthetic transaction data for testing and demo purposes.")

            gc1, gc2 = st.columns(2)
            with gc1:
                num_txns = st.slider("Number of transactions", 100, 5000, 1000, step=100)
            with gc2:
                days_back = st.slider("Days of history", 30, 365, 90)

            fraud_pct = st.slider("Simulated fraud percentage", 1, 20, 5)

            if st.button("🎲 Generate Sample Data", type="primary"):
                with st.spinner(f"Generating {num_txns} transactions..."):
                    now = datetime.now(timezone.utc)
                    created = 0
                    for _ in range(num_txns):
                        is_fraud = random.random() < (fraud_pct / 100)
                        ts = now - timedelta(
                            days=random.randint(0, days_back),
                            hours=random.randint(0, 23),
                            minutes=random.randint(0, 59),
                        )

                        if is_fraud:
                            amount = round(random.uniform(5000, 100000), 2)
                            risk_score = round(random.uniform(60, 100), 2)
                            category = random.choice(["Transfers", "Investments", "Shopping"])
                        else:
                            amount = round(random.uniform(5, 5000), 2)
                            risk_score = round(random.uniform(0, 40), 2)
                            category = random.choice(SAMPLE_CATEGORIES)

                        risk_level = (
                            RiskLevel.CRITICAL if risk_score >= 75
                            else RiskLevel.HIGH if risk_score >= 50
                            else RiskLevel.MEDIUM if risk_score >= 25
                            else RiskLevel.LOW
                        )

                        txn = Transaction(
                            user_id=uuid.UUID(user_id) if user_id else uuid.uuid4(),
                            timestamp=ts,
                            amount=amount,
                            currency="USD",
                            category=category,
                            description=random.choice(SAMPLE_DESCRIPTIONS),
                            source=TransactionSource.SAMPLE,
                            risk_score=risk_score,
                            risk_level=risk_level,
                            anomaly_score=round(random.uniform(0, risk_score * 1.2), 2),
                            fraud_probability=round(risk_score / 100 * random.uniform(0.5, 1.5), 4),
                            is_flagged=risk_score >= 50,
                            ai_explanation=("Synthetic flagged transaction for testing." if is_fraud
                                          else "Synthetic normal transaction."),
                        )
                        db.add(txn)
                        created += 1

                    db.add(AuditLog(
                        user_id=uuid.UUID(user_id) if user_id else None,
                        action="GENERATE_SAMPLE_DATA",
                        entity_type="transaction",
                        new_values={"count": created, "fraud_pct": fraud_pct},
                    ))
                    db.commit()
                    st.success(f"✅ Generated {created} sample transactions ({fraud_pct}% simulated fraud)")
                    st.rerun()
    finally:
        db.close()
