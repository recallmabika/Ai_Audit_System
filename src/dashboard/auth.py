"""Dashboard session-based authentication using direct DB access."""

import streamlit as st
from sqlalchemy import select

from config.database import get_sync_session
from src.api.dependencies import hash_password, verify_password
from src.models import User


def check_auth() -> bool:
    """Check if user is authenticated."""
    return st.session_state.get("authenticated", False) and st.session_state.get("user") is not None


def login_user(email: str, password: str) -> bool:
    """Authenticate user directly against the database."""
    try:
        db = get_sync_session()
        result = db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        db.close()

        if user and verify_password(password, user.password_hash) and user.is_active:
            st.session_state["authenticated"] = True
            st.session_state["user"] = {
                "id": str(user.id),
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role.value,
            }
            return True
    except Exception as e:
        st.error(f"Database connection error: {e}")
    return False


def render_login_page():
    """Render the login form."""
    st.set_page_config(page_title="AI Audit System - Login", page_icon="🛡️", layout="centered")

    # Load custom CSS
    css_path = "src/dashboard/assets/css/custom.css"
    try:
        with open(css_path) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
    except FileNotFoundError:
        pass

    st.markdown("<h1 style='text-align:center;'>🛡️ AI Financial Audit System</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center; color:#94a3b8;'>Continuous Audit Automation Platform</p>", unsafe_allow_html=True)
    st.markdown("---")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("login_form"):
            st.markdown("### Sign In")
            email = st.text_input("Email", placeholder="admin@auditsystem.com")
            password = st.text_input("Password", type="password", placeholder="Enter password")
            submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

            if submitted:
                if email and password:
                    if login_user(email, password):
                        st.success("Login successful!")
                        st.rerun()
                    else:
                        st.error("Invalid email or password")
                else:
                    st.warning("Please enter email and password")

        st.markdown("---")
        st.caption("Default admin: admin@auditsystem.com / Admin@123456")


def get_current_user_id() -> str:
    """Get the current user's ID from session state."""
    return st.session_state.get("user", {}).get("id", "")


def get_current_user_role() -> str:
    """Get the current user's role from session state."""
    return st.session_state.get("user", {}).get("role", "viewer")
