"""Sidebar navigation component for the Streamlit dashboard."""

import streamlit as st


def render_sidebar():
    """Render the navigation sidebar with user info and page links."""
    with st.sidebar:
        st.markdown("## 🛡️ AI Audit System")
        st.markdown("---")

        # User info
        if st.session_state.get("user"):
            user = st.session_state["user"]
            st.markdown(f"**{user.get('full_name', 'User')}**")
            st.caption(f"{user.get('email', '')} • {user.get('role', 'viewer').title()}")
            st.markdown("---")

        # Navigation
        st.markdown("### Navigation")

        pages = {
            "📊 Dashboard": "dashboard",
            "💳 Transactions": "transactions",
            "🔔 Alerts": "alerts",
            "📋 Audit Log": "audit_log",
            "📤 Upload Data": "upload",
            "🤖 Model Training": "model_training",
            "📈 Analytics": "analytics",
        }

        # Admin-only pages
        user_role = st.session_state.get("user", {}).get("role", "viewer")
        if user_role == "admin":
            pages["👥 Users"] = "users"

        pages["👤 Profile"] = "profile"
        pages["⚙️ Settings"] = "settings"

        current_page = st.session_state.get("current_page", "dashboard")

        for label, page_key in pages.items():
            if st.button(label, key=f"nav_{page_key}", use_container_width=True,
                        type="primary" if current_page == page_key else "secondary"):
                st.session_state["current_page"] = page_key
                st.rerun()

        st.markdown("---")

        # Logout
        if st.button("🚪 Logout", use_container_width=True):
            for key in ["token", "user", "current_page", "authenticated"]:
                st.session_state.pop(key, None)
            st.rerun()

        # Footer
        st.markdown("---")
        st.caption("AI Financial Audit System v1.0")
