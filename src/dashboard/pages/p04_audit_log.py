"""Audit Log page: immutable audit trail and continuous audit checks."""

import time
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from sqlalchemy import func, select

from config.database import get_sync_session
from src.dashboard.auth import get_current_user_id, get_current_user_role
from src.dashboard.utils.helpers import status_emoji, time_ago
from src.models import (
    AuditCheck, AuditCheckStatus, AuditCheckTrigger, AuditLog,
    RiskLevel, Transaction,
)


def render():
    st.markdown("# 📋 Audit Log")

    tab1, tab2 = st.tabs(["📝 Audit Trail", "✅ Continuous Audit Checks"])

    db = get_sync_session()
    try:
        with tab1:
            st.markdown("### Complete Audit Trail")

            fc1, fc2 = st.columns(2)
            with fc1:
                action_filter = st.text_input("Filter by action", placeholder="LOGIN, UPLOAD, REVIEW...")
            with fc2:
                entity_filter = st.selectbox("Entity type", ["All", "user", "transaction", "alert", "ml_model", "audit_check"])

            query = select(AuditLog)
            if action_filter:
                query = query.where(AuditLog.action.ilike(f"%{action_filter}%"))
            if entity_filter != "All":
                query = query.where(AuditLog.entity_type == entity_filter)

            logs = db.execute(query.order_by(AuditLog.created_at.desc()).limit(200)).scalars().all()

            if logs:
                data = [{
                    "Time": l.created_at.strftime("%Y-%m-%d %H:%M:%S") if l.created_at else "",
                    "Action": l.action,
                    "Entity": l.entity_type or "—",
                    "User ID": str(l.user_id)[:8] if l.user_id else "SYSTEM",
                    "IP": l.ip_address or "—",
                } for l in logs]
                st.dataframe(pd.DataFrame(data), use_container_width=True, height=500)
            else:
                st.info("No audit logs yet.")

        with tab2:
            st.markdown("### Continuous Audit Check Results")

            # Run manual check button
            role = get_current_user_role()
            if role in ("admin", "auditor"):
                if st.button("🔄 Run Manual Audit Check", type="primary"):
                    start = time.perf_counter()
                    total_txn = db.execute(select(func.count(Transaction.id))).scalar() or 0
                    flagged = db.execute(
                        select(func.count(Transaction.id)).where(Transaction.is_flagged == True)
                    ).scalar() or 0
                    high_risk = db.execute(
                        select(func.count(Transaction.id)).where(
                            Transaction.risk_level.in_([RiskLevel.HIGH, RiskLevel.CRITICAL])
                        )
                    ).scalar() or 0
                    duration_ms = int((time.perf_counter() - start) * 1000)

                    if high_risk > total_txn * 0.1:
                        check_status = AuditCheckStatus.CRITICAL
                    elif flagged > total_txn * 0.05:
                        check_status = AuditCheckStatus.WARNING
                    else:
                        check_status = AuditCheckStatus.PASS

                    check = AuditCheck(
                        transactions_checked=total_txn,
                        transactions_flagged=flagged,
                        transactions_new=0,
                        duration_ms=duration_ms,
                        status=check_status,
                        triggered_by=AuditCheckTrigger.MANUAL,
                        details={"high_risk_count": high_risk},
                    )
                    db.add(check)
                    db.commit()
                    st.success(f"Audit check completed: {check_status.value.upper()} — {total_txn} checked, {flagged} flagged ({duration_ms}ms)")
                    st.rerun()

            # Display checks
            checks = db.execute(
                select(AuditCheck).order_by(AuditCheck.check_timestamp.desc()).limit(50)
            ).scalars().all()

            if checks:
                data = [{
                    "Status": f"{status_emoji(c.status.value)} {c.status.value.upper()}",
                    "Timestamp": c.check_timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    "Checked": c.transactions_checked,
                    "Flagged": c.transactions_flagged,
                    "Duration": f"{c.duration_ms}ms",
                    "Trigger": c.triggered_by.value.title(),
                } for c in checks]
                st.dataframe(pd.DataFrame(data), use_container_width=True, height=400)
            else:
                st.info("No audit checks have been run yet.")
    finally:
        db.close()
