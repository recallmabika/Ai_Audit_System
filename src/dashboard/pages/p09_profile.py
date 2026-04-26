"""User profile page: view info, change password."""

import uuid

import streamlit as st
from sqlalchemy import select

from config.database import get_sync_session
from src.api.dependencies import hash_password, verify_password
from src.dashboard.auth import get_current_user_id
from src.models import User


def render():
    st.markdown("# 👤 Profile")

    db = get_sync_session()
    user_id = get_current_user_id()

    try:
        if not user_id:
            st.error("Not authenticated.")
            return

        user = db.execute(select(User).where(User.id == uuid.UUID(user_id))).scalar_one_or_none()
        if not user:
            st.error("User not found.")
            return

        # Profile info
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### Account Information")
            st.markdown(f"**Name:** {user.full_name}")
            st.markdown(f"**Email:** {user.email}")
            st.markdown(f"**Role:** {user.role.value.title()}")
            st.markdown(f"**Active:** {'Yes' if user.is_active else 'No'}")
            st.markdown(f"**Verified:** {'Yes' if user.is_verified else 'No'}")
            st.markdown(f"**Last Login:** {user.last_login.strftime('%Y-%m-%d %H:%M') if user.last_login else 'Never'}")
            st.markdown(f"**Joined:** {user.created_at.strftime('%Y-%m-%d')}")

        with col2:
            st.markdown("### Update Profile")
            with st.form("update_profile"):
                new_name = st.text_input("Full Name", value=user.full_name)
                if st.form_submit_button("Update Name"):
                    if new_name and new_name != user.full_name:
                        user.full_name = new_name
                        db.commit()
                        st.session_state["user"]["full_name"] = new_name
                        st.success("Name updated!")
                        st.rerun()

        st.markdown("---")

        # Change password
        st.markdown("### Change Password")
        with st.form("change_password"):
            current_pw = st.text_input("Current Password", type="password")
            new_pw = st.text_input("New Password", type="password")
            confirm_pw = st.text_input("Confirm New Password", type="password")

            if st.form_submit_button("Change Password"):
                if not current_pw or not new_pw:
                    st.warning("All fields required.")
                elif new_pw != confirm_pw:
                    st.error("New passwords don't match.")
                elif len(new_pw) < 8:
                    st.error("Password must be at least 8 characters.")
                elif not verify_password(current_pw, user.password_hash):
                    st.error("Current password is incorrect.")
                else:
                    user.password_hash = hash_password(new_pw)
                    db.commit()
                    st.success("Password changed successfully!")

    finally:
        db.close()
