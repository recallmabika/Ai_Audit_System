"""Alerts page: view, acknowledge, and resolve alerts."""

from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from sqlalchemy import func, select

from config.database import get_sync_session
from src.dashboard.auth import get_current_user_role
from src.dashboard.utils.helpers import severity_color, status_emoji
from src.models import Alert, AlertSeverity, AlertStatus, AlertType


def render():
    st.markdown("# 🔔 Alerts")

    db = get_sync_session()
    try:
        # Stats row
        total = db.execute(select(func.count(Alert.id))).scalar() or 0
        active = db.execute(select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACTIVE)).scalar() or 0
        ack = db.execute(select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACKNOWLEDGED)).scalar() or 0
        resolved = db.execute(select(func.count(Alert.id)).where(Alert.status == AlertStatus.RESOLVED)).scalar() or 0

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Alerts", total)
        c2.metric("Active", active)
        c3.metric("Acknowledged", ack)
        c4.metric("Resolved", resolved)

        st.markdown("---")

        # Filters
        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            status_filter = st.selectbox("Status", ["All", "active", "acknowledged", "resolved", "false_positive"])
        with fc2:
            severity_filter = st.selectbox("Severity", ["All", "info", "warning", "critical"])
        with fc3:
            type_filter = st.selectbox("Type", ["All", "anomaly", "fraud", "rule_violation", "threshold_exceeded"])

        query = select(Alert)
        if status_filter != "All":
            query = query.where(Alert.status == AlertStatus(status_filter))
        if severity_filter != "All":
            query = query.where(Alert.severity == AlertSeverity(severity_filter))
        if type_filter != "All":
            query = query.where(Alert.alert_type == AlertType(type_filter))

        alerts = db.execute(query.order_by(Alert.created_at.desc()).limit(100)).scalars().all()

        if not alerts:
            st.info("No alerts found.")
            return

        # Table
        data = [{
            "Status": f"{status_emoji(a.status.value)} {a.status.value.title()}",
            "Severity": a.severity.value.upper(),
            "Type": a.alert_type.value.replace("_", " ").title(),
            "Title": a.title,
            "Created": a.created_at.strftime("%Y-%m-%d %H:%M") if a.created_at else "",
        } for a in alerts]
        st.dataframe(pd.DataFrame(data), use_container_width=True, height=400)

        # Alert detail and actions
        st.markdown("---")
        st.markdown("### Alert Actions")
        role = get_current_user_role()

        alert_options = {f"{status_emoji(a.status.value)} {a.title[:60]}": a for a in alerts}
        selected_key = st.selectbox("Select alert", list(alert_options.keys()))
        alert = alert_options[selected_key]

        st.markdown(f"**{alert.title}**")
        st.markdown(f"Type: {alert.alert_type.value} | Severity: {alert.severity.value} | Status: {alert.status.value}")
        if alert.description:
            st.markdown(f"*{alert.description}*")
        if alert.resolution_note:
            st.markdown(f"Resolution: {alert.resolution_note}")

        if role in ("admin", "auditor"):
            ac1, ac2, ac3 = st.columns(3)
            with ac1:
                if alert.status == AlertStatus.ACTIVE:
                    if st.button("🟡 Acknowledge", key=f"ack_{alert.id}"):
                        alert.status = AlertStatus.ACKNOWLEDGED
                        alert.acknowledged_at = datetime.now(timezone.utc)
                        db.commit()
                        st.success("Alert acknowledged")
                        st.rerun()
            with ac2:
                if alert.status in (AlertStatus.ACTIVE, AlertStatus.ACKNOWLEDGED):
                    note = st.text_input("Resolution note", key=f"note_{alert.id}")
                    if st.button("🟢 Resolve", key=f"resolve_{alert.id}"):
                        alert.status = AlertStatus.RESOLVED
                        alert.resolved_at = datetime.now(timezone.utc)
                        alert.resolution_note = note
                        db.commit()
                        st.success("Alert resolved")
                        st.rerun()
            with ac3:
                if alert.status != AlertStatus.FALSE_POSITIVE:
                    if st.button("⚪ False Positive", key=f"fp_{alert.id}"):
                        alert.status = AlertStatus.FALSE_POSITIVE
                        alert.resolved_at = datetime.now(timezone.utc)
                        db.commit()
                        st.success("Marked as false positive")
                        st.rerun()
    finally:
        db.close()
