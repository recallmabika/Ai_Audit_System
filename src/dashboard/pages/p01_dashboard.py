"""Dashboard page: KPIs, summary charts, recent activity."""

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select

from config.database import get_sync_session
from src.models import Alert, AlertStatus, AuditCheck, MLModel, RiskLevel, Transaction
from src.dashboard.components.charts import (
    risk_pie_chart, category_bar_chart, trend_line_chart, risk_score_gauge
)
from src.dashboard.utils.helpers import format_currency, format_number, format_percentage


def render():
    st.markdown("# 📊 Dashboard")
    st.markdown("Real-time overview of your financial audit system.")

    db = get_sync_session()
    try:
        now = datetime.now(timezone.utc)
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)

        # ── KPIs ──────────────────────────────────────────────────────
        total_txn = db.execute(select(func.count(Transaction.id))).scalar() or 0
        total_amount = float(db.execute(select(func.sum(Transaction.amount))).scalar() or 0)
        flagged = db.execute(select(func.count(Transaction.id)).where(Transaction.is_flagged == True)).scalar() or 0
        active_alerts = db.execute(select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACTIVE)).scalar() or 0
        avg_risk = float(db.execute(select(func.avg(Transaction.risk_score)).where(Transaction.risk_score.isnot(None))).scalar() or 0)
        txn_today = db.execute(select(func.count(Transaction.id)).where(Transaction.created_at >= today)).scalar() or 0

        k1, k2, k3, k4, k5, k6 = st.columns(6)
        k1.metric("Total Transactions", format_number(total_txn))
        k2.metric("Total Value", format_currency(total_amount))
        k3.metric("Flagged", format_number(flagged), f"{format_percentage(flagged/total_txn*100 if total_txn else 0)}")
        k4.metric("Active Alerts", str(active_alerts))
        k5.metric("Avg Risk Score", f"{avg_risk:.1f}")
        k6.metric("Today", format_number(txn_today))

        st.markdown("---")

        # ── Charts Row 1 ──────────────────────────────────────────────
        col1, col2, col3 = st.columns([1, 1, 1])

        # Risk distribution
        with col1:
            risk_result = db.execute(
                select(Transaction.risk_level, func.count(Transaction.id))
                .where(Transaction.risk_level.isnot(None))
                .group_by(Transaction.risk_level)
            ).all()
            risk_dist = {str(r[0].value): r[1] for r in risk_result} if risk_result else {"low": 0}
            st.plotly_chart(risk_pie_chart(risk_dist), use_container_width=True)

        # Category breakdown
        with col2:
            cat_result = db.execute(
                select(Transaction.category, func.count(Transaction.id))
                .group_by(Transaction.category)
                .order_by(func.count(Transaction.id).desc())
                .limit(10)
            ).all()
            cat_data = [{"category": r[0], "count": r[1]} for r in cat_result]
            st.plotly_chart(category_bar_chart(cat_data), use_container_width=True)

        # Risk gauge
        with col3:
            st.plotly_chart(risk_score_gauge(avg_risk), use_container_width=True)

            # Model status
            deployed = db.execute(
                select(MLModel).where(MLModel.is_deployed == True)
            ).scalars().all()
            if deployed:
                st.success(f"✅ {len(deployed)} model(s) deployed")
            else:
                st.warning("⚠️ No models deployed")

        st.markdown("---")

        # ── Charts Row 2: Trends ──────────────────────────────────────
        st.markdown("### 📈 Transaction Trends (Last 30 Days)")
        since = now - timedelta(days=30)
        trend_result = db.execute(
            select(
                func.date(Transaction.timestamp).label("date"),
                func.count(Transaction.id).label("total"),
            )
            .where(Transaction.timestamp >= since)
            .group_by(func.date(Transaction.timestamp))
            .order_by(func.date(Transaction.timestamp))
        ).all()
        trend_data = [{"date": str(r[0]), "total": r[1]} for r in trend_result]
        if trend_data:
            st.plotly_chart(trend_line_chart(trend_data, "date", ["total"], "Daily Transactions"), use_container_width=True)
        else:
            st.info("No transaction data available for trends. Upload some data to get started!")

        # ── Recent Activity ───────────────────────────────────────────
        st.markdown("---")
        col_a, col_b = st.columns(2)

        with col_a:
            st.markdown("### 🔔 Recent Alerts")
            recent_alerts = db.execute(
                select(Alert).order_by(Alert.created_at.desc()).limit(5)
            ).scalars().all()
            if recent_alerts:
                for a in recent_alerts:
                    severity_icon = {"info": "ℹ️", "warning": "⚠️", "critical": "🚨"}.get(a.severity.value, "•")
                    st.markdown(f"{severity_icon} **{a.title}** — {a.status.value.title()}")
            else:
                st.info("No alerts yet.")

        with col_b:
            st.markdown("### ✅ Recent Audit Checks")
            recent_checks = db.execute(
                select(AuditCheck).order_by(AuditCheck.check_timestamp.desc()).limit(5)
            ).scalars().all()
            if recent_checks:
                for c in recent_checks:
                    icon = {"pass": "✅", "warning": "⚠️", "critical": "🚨"}.get(c.status.value, "•")
                    st.markdown(f"{icon} Checked {c.transactions_checked} txns, flagged {c.transactions_flagged} — {c.triggered_by.value}")
            else:
                st.info("No audit checks yet. Run one from the Audit Log page.")

    finally:
        db.close()
