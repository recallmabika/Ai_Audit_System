"""
Streamlit Dashboard Entry Point.
Handles authentication, page routing, and global layout.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from src.dashboard.auth import check_auth, render_login_page
from src.dashboard.components.sidebar import render_sidebar


def load_css():
    """Load custom CSS."""
    css_path = Path(__file__).parent / "assets" / "css" / "custom.css"
    try:
        st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)
    except Exception:
        pass


def main():
    """Main application entry point."""
    # Check auth first
    if not check_auth():
        render_login_page()
        return

    # Authenticated — set up the full layout
    st.set_page_config(
        page_title="AI Financial Audit System",
        page_icon="🛡️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    load_css()

    # Render sidebar navigation
    render_sidebar()

    # Route to the correct page
    page = st.session_state.get("current_page", "dashboard")

    if page == "dashboard":
        from src.dashboard.pages.p01_dashboard import render
    elif page == "transactions":
        from src.dashboard.pages.p02_transactions import render
    elif page == "alerts":
        from src.dashboard.pages.p03_alerts import render
    elif page == "audit_log":
        from src.dashboard.pages.p04_audit_log import render
    elif page == "upload":
        from src.dashboard.pages.p05_upload import render
    elif page == "model_training":
        from src.dashboard.pages.p06_model_training import render
    elif page == "analytics":
        from src.dashboard.pages.p07_analytics import render
    elif page == "users":
        from src.dashboard.pages.p08_users import render
    elif page == "profile":
        from src.dashboard.pages.p09_profile import render
    elif page == "settings":
        from src.dashboard.pages.p10_settings import render
    else:
        from src.dashboard.pages.p01_dashboard import render

    render()


if __name__ == "__main__":
    main()
