"""Registered user personal dashboard calculated from real Firestore records."""

from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from components.charts import (
    build_dashboard_distribution_chart,
    build_dashboard_timeline_chart,
)
from database.firestore import get_user_analyses


def render_dashboard_page() -> None:
    """Display personal metrics, charts, and recent analyses for logged-in users only."""
    user = st.session_state.get("user")
    if st.session_state.get("auth_role") != "registered" or not user:
        st.warning("Please log in to view your personal dashboard.")
        return

    st.header("Personal Analysis Dashboard")
    st.caption(f"Account: **{user.get('full_name', '')}** ({user.get('email', '')})")

    try:
        analyses = get_user_analyses(
            user_id=user["uid"],
            id_token=st.session_state.get("id_token"),
        )
    except Exception as exc:
        st.error(f"Unable to load your saved analyses from Firestore: {exc}")
        return

    total = len(analyses)
    neutral_cnt = sum(1 for a in analyses if a.get("predicted_label") == "Neutral")
    manip_cnt = sum(1 for a in analyses if a.get("predicted_label") == "Manipulative")
    latest_date = str(analyses[0].get("analysis_date", ""))[:19].replace("T", " ") + " UTC" if analyses else "No analyses yet"

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Articles Analyzed", total)
    m2.metric("Neutral Predictions", neutral_cnt)
    m3.metric("Manipulative Predictions", manip_cnt)
    m4.metric("Latest Analysis", latest_date if total else "—")

    if not analyses:
        st.info("You have not saved any analyses yet. Submit an Urdu article to populate your dashboard.")
        if st.button("Go to Single Article Analysis", type="primary"):
            st.session_state["nav_page"] = "Single Article Analysis"
            st.rerun()
        return

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(build_dashboard_distribution_chart(analyses), use_container_width=True)
    with c2:
        st.plotly_chart(build_dashboard_timeline_chart(analyses), use_container_width=True)

    st.subheader("Recent Analyses")
    recent_rows = [
        {
            "Date (UTC)": str(a.get("analysis_date", ""))[:19].replace("T", " "),
            "Article Title": a.get("article_title") or "Untitled Urdu Article",
            "Predicted Label": a.get("predicted_label", ""),
            "Confidence": f"{float(a.get('confidence', 0.0)) * 100:.1f}%",
            "Provisional Score": f"{float(a.get('provisional_bias_score', 0.0)):.2f} / 5.0",
        }
        for a in analyses[:5]
    ]
    st.dataframe(pd.DataFrame(recent_rows), use_container_width=True, hide_index=True)

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Open Full Analysis History", type="primary", use_container_width=True):
            st.session_state["nav_page"] = "Analysis History"
            st.rerun()
    with col_b:
        if st.button("Analyze New Article", use_container_width=True):
            st.session_state["nav_page"] = "Single Article Analysis"
            st.rerun()
