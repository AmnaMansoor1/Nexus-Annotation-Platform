"""Sidebar navigation enforcing role-based page visibility."""

from __future__ import annotations

import sys
from pathlib import Path
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config
from authentication.auth import logout_user

NAV_HOME = "Home"
NAV_ANALYZE = "Single Article Analysis"
NAV_DASHBOARD = "Dashboard"
NAV_HISTORY = "Analysis History"
NAV_ABOUT = "About NEXUS"


def render_sidebar() -> str:
    """Render sidebar branding, role badge, and role-gated navigation links."""
    with st.sidebar:
        logo_path = config.ASSETS_DIR / "logo.png"
        if logo_path.exists():
            col_logo, col_txt = st.columns([1, 3])
            with col_logo:
                st.image(str(logo_path), width=46)
            with col_txt:
                st.markdown("### NEXUS")
                st.caption("Public Analysis Platform")
        else:
            st.markdown("### NEXUS — Public Analysis")

        st.divider()

        role = st.session_state.get("auth_role", "landing")
        user = st.session_state.get("user")

        if role == "registered" and user:
            st.success(f"Signed in: **{user.get('full_name', 'User')}**")
            st.caption(f"{user.get('user_type', 'User')} | {user.get('email', '')}")
            nav_options = [NAV_HOME, NAV_ANALYZE, NAV_DASHBOARD, NAV_HISTORY, NAV_ABOUT]
        elif role == "guest":
            st.info("**Guest Session** — Single-article analysis, PDF reports, and share links enabled.")
            nav_options = [NAV_HOME, NAV_ANALYZE, NAV_ABOUT]
        else:
            st.info("Choose **Continue as Guest** or **Sign Up / Login** to begin.")
            nav_options = [NAV_HOME, NAV_ANALYZE, NAV_ABOUT]

        current = st.session_state.get("nav_page", NAV_HOME)
        if current not in nav_options:
            current = NAV_HOME

        selected = st.radio(
            "Navigation",
            options=nav_options,
            index=nav_options.index(current),
            key="sidebar_nav_radio",
        )
        if selected != st.session_state.get("nav_page"):
            st.session_state["nav_page"] = selected
            st.session_state["auth_view"] = None
            st.rerun()

        st.divider()
        if role == "registered" and user:
            if st.button("Logout", use_container_width=True, key="sidebar_logout_btn"):
                logout_user()
                st.session_state["nav_page"] = NAV_HOME
                st.session_state["auth_view"] = None
                st.rerun()
        else:
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Login", use_container_width=True, key="sidebar_login_btn"):
                    st.session_state["auth_view"] = "login"
                    st.rerun()
            with c2:
                if st.button("Sign Up", use_container_width=True, key="sidebar_signup_btn"):
                    st.session_state["auth_view"] = "signup"
                    st.rerun()

    return st.session_state.get("nav_page", NAV_HOME)
