"""User management page (Admin only)."""

import uuid

import pandas as pd
import streamlit as st
from sqlalchemy import func, select

from config.database import get_sync_session
from src.api.dependencies import hash_password
from src.dashboard.auth import get_current_user_role
from src.models import User, UserRole


def render():
    st.markdown("# 👥 User Management")

    role = get_current_user_role()
    if role != "admin":
        st.error("Admin access required.")
        return

    db = get_sync_session()
    try:
        # User stats
        total = db.execute(select(func.count(User.id))).scalar() or 0
        admins = db.execute(select(func.count(User.id)).where(User.role == UserRole.ADMIN)).scalar() or 0
        auditors = db.execute(select(func.count(User.id)).where(User.role == UserRole.AUDITOR)).scalar() or 0
        viewers = db.execute(select(func.count(User.id)).where(User.role == UserRole.VIEWER)).scalar() or 0

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Users", total)
        c2.metric("Admins", admins)
        c3.metric("Auditors", auditors)
        c4.metric("Viewers", viewers)

        st.markdown("---")

        # Users table
        users = db.execute(select(User).order_by(User.created_at.desc())).scalars().all()
        if users:
            data = [{
                "Name": u.full_name,
                "Email": u.email,
                "Role": u.role.value.title(),
                "Active": "✅" if u.is_active else "❌",
                "Last Login": u.last_login.strftime("%Y-%m-%d %H:%M") if u.last_login else "Never",
                "Created": u.created_at.strftime("%Y-%m-%d"),
            } for u in users]
            st.dataframe(pd.DataFrame(data), use_container_width=True)

        st.markdown("---")

        # Create new user
        st.markdown("### Create New User")
        with st.form("create_user"):
            nc1, nc2 = st.columns(2)
            with nc1:
                full_name = st.text_input("Full Name")
                email = st.text_input("Email")
            with nc2:
                password = st.text_input("Password", type="password")
                new_role = st.selectbox("Role", ["viewer", "auditor", "admin"])

            if st.form_submit_button("Create User", type="primary"):
                if full_name and email and password:
                    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
                    if existing:
                        st.error("Email already exists.")
                    else:
                        user = User(
                            email=email,
                            full_name=full_name,
                            password_hash=hash_password(password),
                            role=UserRole(new_role),
                            is_active=True,
                            is_verified=True,
                        )
                        db.add(user)
                        db.commit()
                        st.success(f"User '{full_name}' created!")
                        st.rerun()
                else:
                    st.warning("All fields are required.")

        # Toggle user status
        st.markdown("---")
        st.markdown("### Manage User")
        if users:
            user_options = {f"{u.full_name} ({u.email})": u for u in users}
            selected = st.selectbox("Select user", list(user_options.keys()))
            user = user_options[selected]

            mc1, mc2, mc3 = st.columns(3)
            with mc1:
                new_role = st.selectbox("Change role", ["viewer", "auditor", "admin"],
                                       index=["viewer", "auditor", "admin"].index(user.role.value),
                                       key="edit_role")
                if st.button("Update Role"):
                    user.role = UserRole(new_role)
                    db.commit()
                    st.success("Role updated!")
                    st.rerun()
            with mc2:
                if user.is_active:
                    if st.button("🔒 Disable User"):
                        user.is_active = False
                        db.commit()
                        st.success("User disabled.")
                        st.rerun()
                else:
                    if st.button("🔓 Enable User"):
                        user.is_active = True
                        db.commit()
                        st.success("User enabled.")
                        st.rerun()
            with mc3:
                new_pw = st.text_input("New password", type="password", key="reset_pw")
                if st.button("Reset Password"):
                    if new_pw:
                        user.password_hash = hash_password(new_pw)
                        db.commit()
                        st.success("Password reset!")
                    else:
                        st.warning("Enter a new password.")
    finally:
        db.close()
