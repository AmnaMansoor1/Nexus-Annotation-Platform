"""NEXUS — Public Analysis Platform (Platform 2) main Streamlit entrypoint."""

from __future__ import annotations

import sys
from pathlib import Path
import streamlit as st

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config
from components.sidebar import (
    NAV_ABOUT,
    NAV_ANALYZE,
    NAV_DASHBOARD,
    NAV_HISTORY,
    NAV_HOME,
    render_sidebar,
)
from views.about import render_about_page
from views.auth_views import render_login_page, render_signup_page
from views.dashboard import render_dashboard_page
from views.history import render_history_page
from views.home import render_home_page
from views.shared_result import render_shared_result_page
from views.single_analysis import render_single_analysis_page


def _inject_custom_css() -> None:
    css_path = config.ASSETS_DIR / "styles.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def main() -> None:
    logo_icon = str(config.ASSETS_DIR / "logo.png") if (config.ASSETS_DIR / "logo.png").exists() else None
    st.set_page_config(
        page_title="NEXUS — Urdu News Media Manipulation Detection",
        page_icon=logo_icon,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_custom_css()

    # Initialize session defaults
    st.session_state.setdefault("auth_role", "landing")
    st.session_state.setdefault("user", None)
    st.session_state.setdefault("id_token", None)
    st.session_state.setdefault("nav_page", NAV_HOME)
    st.session_state.setdefault("auth_view", None)

    # Check if user opened a public shareable link (?share=<share_id>)
    share_param = st.query_params.get("share")
    if isinstance(share_param, list):
        share_param = share_param[0] if share_param else None
    if share_param:
        render_sidebar()
        render_shared_result_page(str(share_param))
        return

    selected_nav = render_sidebar()
    auth_view = st.session_state.get("auth_view")

    if auth_view == "login":
        render_login_page()
        return
    if auth_view == "signup":
        render_signup_page()
        return

    if selected_nav == NAV_HOME:
        render_home_page()
    elif selected_nav == NAV_ANALYZE:
        render_single_analysis_page()
    elif selected_nav == NAV_DASHBOARD:
        render_dashboard_page()
    elif selected_nav == NAV_HISTORY:
        render_history_page()
    elif selected_nav == NAV_ABOUT:
        render_about_page()
    else:
        render_home_page()


if __name__ == "__main__":
    main()
