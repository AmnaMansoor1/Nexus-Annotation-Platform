"""Landing / Home page for NEXUS Public Analysis Platform."""

from __future__ import annotations

import streamlit as st
import config


def render_home_page() -> None:
    """Render the NEXUS introduction, entry choices, and platform overview."""
    st.markdown(
        """
        <div class="nexus-hero">
            <h1>NEXUS &mdash; Urdu News Media Manipulation Detection</h1>
            <p>
                NEXUS is an AI-powered research platform designed to analyze Urdu news articles
                and identify potentially manipulative framing in news content. It uses a fine-tuned
                multilingual transformer model to distinguish between neutral and manipulative language.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    role = st.session_state.get("auth_role", "landing")
    user = st.session_state.get("user")

    if role == "registered" and user:
        st.success(f"Welcome back, **{user.get('full_name', 'Researcher')}**! You are signed in.")
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("Analyze an Urdu Article", type="primary", use_container_width=True):
                st.session_state["nav_page"] = "Single Article Analysis"
                st.rerun()
        with c2:
            if st.button("Open My Dashboard", use_container_width=True):
                st.session_state["nav_page"] = "Dashboard"
                st.rerun()
        with c3:
            if st.button("View Analysis History", use_container_width=True):
                st.session_state["nav_page"] = "Analysis History"
                st.rerun()
    else:
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("Continue as Guest", type="primary", use_container_width=True):
                st.session_state["auth_role"] = "guest"
                st.session_state["auth_view"] = None
                st.session_state["nav_page"] = "Single Article Analysis"
                st.rerun()
        with c2:
            if st.button("Login to Account", use_container_width=True):
                st.session_state["auth_view"] = "login"
                st.rerun()
        with c3:
            if st.button("Create Free Account (Sign Up)", use_container_width=True):
                st.session_state["auth_view"] = "signup"
                st.rerun()

    st.write("")
    f1, f2, f3 = st.columns(3)
    with f1:
        st.markdown(
            """
            <div class="nexus-card">
                <h4>Fine-Tuned XLM-RoBERTa</h4>
                <p style="color:#475569;font-size:0.93rem;">
                    Powered by our local <code>FacebookAI/xlm-roberta-base</code> binary
                    classifier trained on the curated 1,300-article Hybrid Human + LLM
                    Urdu corpus (70.77% test accuracy, 0.6955 Macro F1).
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f2:
        st.markdown(
            """
            <div class="nexus-card">
                <h4>Transparent Confidence &amp; Score</h4>
                <p style="color:#475569;font-size:0.93rem;">
                    Inspect Neutral vs. Manipulative softmax probabilities, a provisional
                    0.0&ndash;5.0 probability-scaled score, and genuine Input &times; Gradient
                    token sensitivity highlights.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f3:
        st.markdown(
            """
            <div class="nexus-card">
                <h4>PDF Reports &amp; Private History</h4>
                <p style="color:#475569;font-size:0.93rem;">
                    Download Urdu-formatted ReportLab PDFs and generate shareable result
                    links as a Guest or Registered User. Registered accounts save private
                    history and personal analytics in Cloud Firestore.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
