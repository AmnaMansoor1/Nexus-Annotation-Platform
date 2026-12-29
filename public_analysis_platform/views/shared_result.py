"""Public view for shared result links (`?share=<share_id>`)."""

from __future__ import annotations

import sys
from pathlib import Path
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from components.result_cards import render_analysis_results
from database.firestore import get_shared_result


def render_shared_result_page(share_id: str) -> None:
    """Display only the intentionally shared public snapshot without exposing private account info."""
    st.markdown(
        """
        <div class="nexus-hero">
            <h1>NEXUS &mdash; Shared Analysis Result</h1>
            <p>Public view of an individual NEXUS Urdu media framing analysis report.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    try:
        shared_doc = get_shared_result(share_id)
    except Exception as exc:
        st.error(f"Could not retrieve shared result: {exc}")
        return

    if not shared_doc:
        st.error("Shared result link is invalid, expired, or no longer active.")
        if st.button("Go to NEXUS Home"):
            st.query_params.clear()
            st.rerun()
        return

    pub = shared_doc.get("public_result") or {}
    st.caption(f"Share ID: `{shared_doc.get('share_id')}` | Shared at: {shared_doc.get('created_at', '')}")

    render_analysis_results(pub, allow_share_creation=False, context_key="shared")

    st.markdown("---")
    if st.button("Analyze Your Own Urdu Article on NEXUS", type="primary"):
        st.query_params.clear()
        st.session_state["auth_role"] = "guest"
        st.session_state["nav_page"] = "Single Article Analysis"
        st.rerun()
