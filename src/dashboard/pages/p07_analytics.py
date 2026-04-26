"""Analytics page: advanced charts, trends, distributions, heatmaps."""

from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st
from sqlalchemy import extract, func, select

from config.database import get_sync_session
from src.dashboard.components.charts import (
    amount_histogram,
    category_bar_chart,
    heatmap_chart,
    risk_pie_chart,
    trend_line_chart,
)
from src.models import Alert, RiskLevel, Transaction


def render():
    st.markdown("# 📈 Analytics")

    db = get_sync_session()
    try:
        days = st.slider("Analysis period (days)", 7, 365, 90)
        since = datetime.now(timezone.utc) - timedelta(days=days)

        st.markdown("---")

        # ── Row 1: Trends ─────────────────────────────────────────────
        st.markdown("### Transaction Volume Trend")
        volume = db.execute(
            select(
                func.date(Transaction.timestamp).label("date"),
                func.count(Transaction.id).label("count"),
                func.sum(Transaction.amount).label("total_amount"),
            )
            .where(Transaction.timestamp >= since)
            .group_by(func.date(Transaction.timestamp))
            .order_by(func.date(Transaction.timestamp))
        ).all()
        vol_data = [{"date": str(r[0]), "count": r[1], "total_amount": float(r[2] or 0)} for r in volume]
        if vol_data:
            st.plotly_chart(trend_line_chart(vol_data, "date", ["count"], "Daily Transaction Count"), use_container_width=True)
        else:
            st.info("No data available for the selected period.")

        # ── Row 2: Flagged Trend ──────────────────────────────────────
        st.markdown("### Flagged Transactions Trend")
        flagged_data = db.execute(
            select(
                func.date(Transaction.timestamp).label("date"),
                func.count(Transaction.id).label("total"),
                func.sum(
                    func.cast(Transaction.is_flagged, db.bind.dialect.type_descriptor(type(Transaction.is_flagged.type)))
                ).label("flagged"),
            )
            .where(Transaction.timestamp >= since)
            .group_by(func.date(Transaction.timestamp))
            .order_by(func.date(Transaction.timestamp))
        ).all() if False else []  # Simplified fallback below

        # Simpler flagged query
        total_by_date = db.execute(
            select(func.date(Transaction.timestamp), func.count(Transaction.id))
            .where(Transaction.timestamp >= since)
            .group_by(func.date(Transaction.timestamp))
            .order_by(func.date(Transaction.timestamp))
        ).all()
        flagged_by_date = db.execute(
            select(func.date(Transaction.timestamp), func.count(Transaction.id))
            .where(Transaction.timestamp >= since, Transaction.is_flagged == True)
            .group_by(func.date(Transaction.timestamp))
        ).all()
        flagged_map = {str(r[0]): r[1] for r in flagged_by_date}
        f_data = [{"date": str(r[0]), "total": r[1], "flagged": flagged_map.get(str(r[0]), 0)} for r in total_by_date]
        if f_data:
            st.plotly_chart(trend_line_chart(f_data, "date", ["total", "flagged"], "Total vs Flagged"), use_container_width=True)

        st.markdown("---")

        # ── Row 3: Distributions ──────────────────────────────────────
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("### Risk Distribution")
            risk_result = db.execute(
                select(Transaction.risk_level, func.count(Transaction.id))
                .where(Transaction.risk_level.isnot(None), Transaction.timestamp >= since)
                .group_by(Transaction.risk_level)
            ).all()
            risk_dist = {str(r[0].value): r[1] for r in risk_result} if risk_result else {"low": 0}
            st.plotly_chart(risk_pie_chart(risk_dist), use_container_width=True)

        with col2:
            st.markdown("### Category Breakdown")
            cat_result = db.execute(
                select(Transaction.category, func.count(Transaction.id))
                .where(Transaction.timestamp >= since)
                .group_by(Transaction.category)
                .order_by(func.count(Transaction.id).desc())
                .limit(10)
            ).all()
            cat_data = [{"category": r[0], "count": r[1]} for r in cat_result]
            st.plotly_chart(category_bar_chart(cat_data), use_container_width=True)

        st.markdown("---")

        # ── Row 4: Amount Distribution ────────────────────────────────
        st.markdown("### Amount Distribution")
        amounts_result = db.execute(
            select(Transaction.amount)
            .where(Transaction.timestamp >= since)
            .limit(5000)
        ).scalars().all()
        if amounts_result:
            amounts = [float(a) for a in amounts_result]
            st.plotly_chart(amount_histogram(amounts), use_container_width=True)

        # ── Row 5: Time Heatmap ───────────────────────────────────────
        st.markdown("### Transaction Time Heatmap")
        heatmap_result = db.execute(
            select(
                extract("dow", Transaction.timestamp).label("day_of_week"),
                extract("hour", Transaction.timestamp).label("hour"),
                func.count(Transaction.id).label("count"),
            )
            .where(Transaction.timestamp >= since)
            .group_by("day_of_week", "hour")
        ).all()
        hm_data = [{"day_of_week": int(r[0]), "hour": int(r[1]), "count": r[2]} for r in heatmap_result]
        if hm_data:
            st.plotly_chart(heatmap_chart(hm_data), use_container_width=True)

        # ── Summary Stats ─────────────────────────────────────────────
        st.markdown("---")
        st.markdown("### Summary Statistics")
        total = db.execute(select(func.count(Transaction.id)).where(Transaction.timestamp >= since)).scalar() or 0
        total_amount = float(db.execute(select(func.sum(Transaction.amount)).where(Transaction.timestamp >= since)).scalar() or 0)
        avg_amount = float(db.execute(select(func.avg(Transaction.amount)).where(Transaction.timestamp >= since)).scalar() or 0)
        max_amount = float(db.execute(select(func.max(Transaction.amount)).where(Transaction.timestamp >= since)).scalar() or 0)
        min_amount = float(db.execute(select(func.min(Transaction.amount)).where(Transaction.timestamp >= since)).scalar() or 0)

        sc1, sc2, sc3, sc4, sc5 = st.columns(5)
        sc1.metric("Total Txns", f"{total:,}")
        sc2.metric("Total Amount", f"${total_amount:,.2f}")
        sc3.metric("Avg Amount", f"${avg_amount:,.2f}")
        sc4.metric("Max", f"${max_amount:,.2f}")
        sc5.metric("Min", f"${min_amount:,.2f}")

    finally:
        db.close()
