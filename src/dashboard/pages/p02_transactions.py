"""Transactions page: filterable, searchable table with review actions."""

import uuid
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from sqlalchemy import func, select

from config.database import get_sync_session
from src.dashboard.auth import get_current_user_role
from src.dashboard.utils.helpers import format_currency, risk_color
from src.models import RiskLevel, Transaction, TransactionStatus


def render():
    st.markdown("# 💳 Transactions")

    db = get_sync_session()
    try:
        # ── Filters ───────────────────────────────────────────────────
        with st.expander("🔍 Filters", expanded=True):
            fc1, fc2, fc3, fc4 = st.columns(4)
            with fc1:
                search = st.text_input("Search", placeholder="Description, ID, category...")
            with fc2:
                categories = db.execute(
                    select(Transaction.category).distinct().order_by(Transaction.category)
                ).scalars().all()
                category = st.selectbox("Category", ["All"] + list(categories))
            with fc3:
                risk_level = st.selectbox("Risk Level", ["All", "low", "medium", "high", "critical"])
            with fc4:
                status = st.selectbox("Status", ["All", "pending", "reviewed", "approved", "rejected"])

            fc5, fc6, fc7 = st.columns(3)
            with fc5:
                flagged_only = st.checkbox("Flagged only")
            with fc6:
                min_amount = st.number_input("Min Amount", value=0.0, step=100.0)
            with fc7:
                max_amount = st.number_input("Max Amount", value=0.0, step=100.0, help="0 = no limit")

        # ── Build query ───────────────────────────────────────────────
        query = select(Transaction)
        count_query = select(func.count(Transaction.id))
        filters = []

        if search:
            pattern = f"%{search}%"
            f = Transaction.description.ilike(pattern) | Transaction.category.ilike(pattern) | Transaction.external_id.ilike(pattern)
            filters.append(f)
        if category != "All":
            filters.append(Transaction.category == category)
        if risk_level != "All":
            filters.append(Transaction.risk_level == RiskLevel(risk_level))
        if status != "All":
            filters.append(Transaction.status == TransactionStatus(status))
        if flagged_only:
            filters.append(Transaction.is_flagged == True)
        if min_amount > 0:
            filters.append(Transaction.amount >= min_amount)
        if max_amount > 0:
            filters.append(Transaction.amount <= max_amount)

        for f in filters:
            query = query.where(f)
            count_query = count_query.where(f)

        total = db.execute(count_query).scalar() or 0

        # ── Pagination ────────────────────────────────────────────────
        page_size = st.selectbox("Page size", [20, 50, 100], index=0, key="txn_page_size")
        total_pages = max(1, (total + page_size - 1) // page_size)
        page = st.number_input("Page", min_value=1, max_value=total_pages, value=1, key="txn_page")
        offset = (page - 1) * page_size

        st.markdown(f"**{total:,}** transactions found — Page {page} of {total_pages}")

        # ── Fetch data ────────────────────────────────────────────────
        rows = db.execute(
            query.order_by(Transaction.timestamp.desc()).offset(offset).limit(page_size)
        ).scalars().all()

        if not rows:
            st.info("No transactions found. Upload data from the Upload page.")
            return

        # ── Display table ─────────────────────────────────────────────
        data = []
        for t in rows:
            data.append({
                "ID": str(t.id)[:8],
                "Timestamp": t.timestamp.strftime("%Y-%m-%d %H:%M") if t.timestamp else "",
                "Amount": format_currency(float(t.amount), t.currency),
                "Category": t.category,
                "Risk Score": f"{t.risk_score:.0f}" if t.risk_score else "—",
                "Risk Level": (t.risk_level.value.upper() if t.risk_level else "—"),
                "Flagged": "🚩" if t.is_flagged else "",
                "Status": t.status.value.title(),
                "Source": t.source.value if t.source else "",
            })

        df = pd.DataFrame(data)
        st.dataframe(df, use_container_width=True, height=600)

        # ── Transaction Detail / Review ───────────────────────────────
        st.markdown("---")
        st.markdown("### 🔎 Transaction Detail")
        if rows:
            txn_options = {f"{str(t.id)[:8]} | {format_currency(float(t.amount))} | {t.category}": t for t in rows}
            selected_key = st.selectbox("Select transaction", list(txn_options.keys()))
            txn = txn_options[selected_key]

            dc1, dc2 = st.columns(2)
            with dc1:
                st.markdown(f"**ID:** `{txn.id}`")
                st.markdown(f"**Amount:** {format_currency(float(txn.amount), txn.currency)}")
                st.markdown(f"**Category:** {txn.category}")
                st.markdown(f"**Timestamp:** {txn.timestamp}")
                st.markdown(f"**Source:** {txn.source.value if txn.source else '—'}")
                st.markdown(f"**Description:** {txn.description or '—'}")
            with dc2:
                st.markdown(f"**Risk Score:** {txn.risk_score or '—'}")
                st.markdown(f"**Risk Level:** {txn.risk_level.value if txn.risk_level else '—'}")
                st.markdown(f"**Anomaly Score:** {txn.anomaly_score or '—'}")
                st.markdown(f"**Fraud Probability:** {f'{txn.fraud_probability:.1%}' if txn.fraud_probability else '—'}")
                st.markdown(f"**Status:** {txn.status.value.title()}")
                if txn.ai_explanation:
                    st.markdown(f"**AI Explanation:** {txn.ai_explanation}")

            # Review actions (auditor/admin only)
            role = get_current_user_role()
            if role in ("admin", "auditor"):
                st.markdown("#### Auditor Actions")
                rc1, rc2, rc3 = st.columns(3)
                with rc1:
                    if st.button("✅ Approve", key=f"approve_{txn.id}"):
                        txn.status = TransactionStatus.APPROVED
                        txn.reviewed_at = datetime.now(timezone.utc)
                        db.commit()
                        st.success("Transaction approved")
                        st.rerun()
                with rc2:
                    if st.button("❌ Reject", key=f"reject_{txn.id}"):
                        txn.status = TransactionStatus.REJECTED
                        txn.reviewed_at = datetime.now(timezone.utc)
                        db.commit()
                        st.success("Transaction rejected")
                        st.rerun()
                with rc3:
                    if st.button("⚪ False Positive", key=f"fp_{txn.id}"):
                        txn.is_false_positive = True
                        txn.is_flagged = False
                        db.commit()
                        st.success("Marked as false positive")
                        st.rerun()

    finally:
        db.close()
