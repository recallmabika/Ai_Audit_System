"""System and user settings page."""

import streamlit as st
from sqlalchemy import select

from config.database import get_sync_session
from src.dashboard.auth import get_current_user_role
from src.models import SystemSetting


def render():
    st.markdown("# ⚙️ Settings")

    tab1, tab2 = st.tabs(["🔧 System Settings", "🎨 User Preferences"])

    db = get_sync_session()
    try:
        with tab1:
            role = get_current_user_role()
            if role != "admin":
                st.warning("System settings are view-only for non-admin users.")

            settings = db.execute(select(SystemSetting).order_by(SystemSetting.key)).scalars().all()

            if settings:
                for s in settings:
                    with st.expander(f"**{s.key}**"):
                        st.markdown(f"*{s.description or 'No description'}*")
                        st.json(s.value)
                        if role == "admin":
                            new_val = st.text_area(f"Edit {s.key}", value=str(s.value), key=f"edit_{s.key}")
                            if st.button("Save", key=f"save_{s.key}"):
                                try:
                                    import json
                                    s.value = json.loads(new_val)
                                    db.commit()
                                    st.success(f"Setting '{s.key}' updated!")
                                except Exception as e:
                                    st.error(f"Invalid JSON: {e}")
            else:
                st.info("No system settings configured yet.")

            # Add new setting
            if role == "admin":
                st.markdown("---")
                st.markdown("### Add Setting")
                with st.form("add_setting"):
                    key = st.text_input("Key")
                    value = st.text_area("Value (JSON)")
                    desc = st.text_input("Description")
                    if st.form_submit_button("Add"):
                        if key:
                            import json
                            try:
                                parsed = json.loads(value) if value else None
                            except Exception:
                                parsed = value
                            setting = SystemSetting(key=key, value=parsed, description=desc)
                            db.add(setting)
                            db.commit()
                            st.success(f"Setting '{key}' added!")
                            st.rerun()

        with tab2:
            st.markdown("### Display Preferences")
            theme = st.selectbox("Theme", ["Dark", "Light"], index=0)
            page_size = st.selectbox("Default page size", [20, 50, 100], index=0)
            auto_refresh = st.checkbox("Auto-refresh dashboard", value=False)
            notif = st.checkbox("Enable browser notifications", value=True)

            if st.button("Save Preferences"):
                st.session_state["preferences"] = {
                    "theme": theme.lower(),
                    "page_size": page_size,
                    "auto_refresh": auto_refresh,
                    "notifications": notif,
                }
                st.success("Preferences saved!")

            st.markdown("---")
            st.markdown("### About")
            st.markdown("**AI Financial Audit System** v1.0.0")
            st.markdown("Continuous audit automation platform powered by machine learning.")
            st.markdown("Built with FastAPI, Streamlit, PostgreSQL, and scikit-learn.")
    finally:
        db.close()
