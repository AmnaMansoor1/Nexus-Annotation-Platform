"""Private Analysis History page with search, filter, sort, view, and PDF export."""

from __future__ import annotations

import sys
from pathlib import Path
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from components.result_cards import render_analysis_results
from database.firestore import get_analysis_by_id, get_user_analyses
from reports.pdf_generator import generate_analysis_pdf


def render_history_page() -> None:
    """Display, search, filter, and inspect saved analyses belonging to the current user."""
    user = st.session_state.get("user")
    if st.session_state.get("auth_role") != "registered" or not user:
        st.warning("Analysis History is available to registered users only. Please log in.")
        return

    st.header("Analysis History")
    st.caption("View your saved analyses without re-running inference, or export any report as PDF.")

    try:
        analyses = get_user_analyses(
            user_id=user["uid"],
            id_token=st.session_state.get("id_token"),
        )
    except Exception as exc:
        st.error(f"Could not fetch analysis history: {exc}")
        return

    if not analyses:
        st.info("No saved analyses found yet for your account.")
        return

    # Search, Filter & Sort Controls
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        search_query = st.text_input("Search by Article Title", placeholder="Filter by title keyword...")
    with c2:
        label_filter = st.selectbox("Filter by Prediction", ["All", "Neutral", "Manipulative"])
    with c3:
        sort_order = st.selectbox("Sort by Date", ["Newest First", "Oldest First"])

    filtered = list(analyses)
    if search_query.strip():
        q = search_query.strip().lower()
        filtered = [a for a in filtered if q in str(a.get("article_title", "")).lower()]
    if label_filter != "All":
        filtered = [a for a in filtered if str(a.get("predicted_label")) == label_filter]
    filtered.sort(
        key=lambda r: str(r.get("analysis_date", "")),
        reverse=(sort_order == "Newest First"),
    )

    st.caption(f"Showing **{len(filtered)}** of **{len(analyses)}** saved analyses")

    # Structured Table Header
    h1, h2, h3, h4, h5, h6 = st.columns([1.4, 2.2, 1.1, 1.0, 1.1, 1.6])
    h1.markdown("**Date (UTC)**")
    h2.markdown("**Article Title**")
    h3.markdown("**Predicted Label**")
    h4.markdown("**Confidence**")
    h5.markdown("**Provisional Score**")
    h6.markdown("**Action**")
    st.divider()

    for idx, item in enumerate(filtered):
        aid = str(item.get("analysis_id", f"row_{idx}"))
        date_disp = str(item.get("analysis_date", ""))[:19].replace("T", " ")
        title_disp = str(item.get("article_title") or "Untitled Urdu Article")
        label_disp = str(item.get("predicted_label", ""))
        conf_disp = f"{float(item.get('confidence', 0.0)) * 100:.1f}%"
        score_disp = f"{float(item.get('provisional_bias_score', 0.0)):.2f} / 5.0"

        r1, r2, r3, r4, r5, r6 = st.columns([1.4, 2.2, 1.1, 1.0, 1.1, 1.6])
        r1.write(date_disp)
        r2.write(title_disp)
        r3.write(f"**{label_disp}**")
        r4.write(conf_disp)
        r5.write(score_disp)
        with r6:
            b1, b2 = st.columns(2)
            with b1:
                if st.button("View", key=f"hist_view_{aid}", use_container_width=True):
                    try:
                        detail = get_analysis_by_id(
                            analysis_id=aid,
                            requesting_user_id=user["uid"],
                            id_token=st.session_state.get("id_token"),
                        )
                        if detail:
                            st.session_state["selected_history_result"] = detail
                    except Exception as exc:
                        st.error(str(exc))
            with b2:
                try:
                    pdf_bytes = generate_analysis_pdf(item)
                    st.download_button(
                        label="PDF",
                        data=pdf_bytes,
                        file_name=f"NEXUS_Analysis_{aid}.pdf",
                        mime="application/pdf",
                        key=f"hist_pdf_{aid}",
                        use_container_width=True,
                    )
                except Exception:
                    st.caption("PDF err")

    selected = st.session_state.get("selected_history_result")
    if selected:
        st.markdown("---")
        top_c1, top_c2 = st.columns([4, 1])
        with top_c1:
            st.subheader(f"Saved Analysis Details (`{selected.get('analysis_id')}`)")
        with top_c2:
            if st.button("Close Details", use_container_width=True):
                st.session_state.pop("selected_history_result", None)
                st.rerun()
        render_analysis_results(selected, allow_share_creation=True, context_key="history")
