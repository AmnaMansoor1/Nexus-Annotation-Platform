"""Reusable results dashboard component for live, history, and shared views."""

from __future__ import annotations

import html
import sys
from pathlib import Path
from urllib.parse import urlencode
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config
from components.article_highlighter import render_highlighted_urdu_article
from components.charts import build_probability_bar_chart
from database.firestore import create_shareable_result
from reports.pdf_generator import generate_analysis_pdf


def render_analysis_results(
    result: dict,
    allow_share_creation: bool = True,
    context_key: str = "live",
) -> None:
    """Render prediction card, confidence metrics, chart, metadata, PDF, and share link."""
    pred_label = str(result.get("predicted_label", "Neutral"))
    is_neutral = pred_label.lower() == "neutral"

    n_prob = float(result.get("neutral_probability", 0.0))
    m_prob = float(result.get("manipulative_probability", 0.0))
    conf = float(result.get("confidence", max(n_prob, m_prob)))
    prov_score = float(result.get("provisional_bias_score", 5.0 * m_prob))
    analysis_id = str(result.get("analysis_id", "N/A"))
    art_title = str(result.get("article_title") or "Untitled Urdu Article")
    word_count = int(result.get("word_count", 0))
    date_str = str(result.get("analysis_date", ""))[:19].replace("T", " ") + " UTC"

    # A. Main Prediction Card
    card_cls = "nexus-verdict-neutral" if is_neutral else "nexus-verdict-manip"
    badge_color = "#15803d" if is_neutral else "#c2410c"
    st.markdown(
        f"""
        <div class="{card_cls}">
            <div style="font-size:0.85rem;font-weight:700;color:{badge_color};letter-spacing:0.06em;">
                NEXUS AI CLASSIFICATION VERDICT
            </div>
            <div style="font-size:2rem;font-weight:800;color:{badge_color};margin:4px 0;">
                {html.escape(pred_label.upper())}
            </div>
            <div style="font-size:0.9rem;color:#334155;">
                Note: This verdict is an AI model prediction reflecting framing probability,
                not a definitive human or factual-truth judgment.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    # B. Model Confidence Cards + Confidence Progress Indicator
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Neutral Probability", f"{n_prob * 100:.1f}%")
    c2.metric("Manipulative Probability", f"{m_prob * 100:.1f}%")
    c3.metric("Model Confidence", f"{conf * 100:.1f}%")
    c4.metric("Provisional Bias Score", f"{prov_score:.2f} / 5.00")

    st.caption(f"Predicted-Class Confidence Indicator ({conf * 100:.1f}%)")
    st.progress(min(1.0, max(0.0, conf)))

    # C. Probability Visualization + D. Article Info
    col_chart, col_meta = st.columns([1.3, 1.0])
    with col_chart:
        st.plotly_chart(
            build_probability_bar_chart(n_prob, m_prob),
            use_container_width=True,
            key=f"prob_chart_{context_key}_{analysis_id}",
        )
    with col_meta:
        st.markdown('<div class="nexus-card">', unsafe_allow_html=True)
        st.markdown("**Article Information**")
        st.write(f"**Title:** {art_title}")
        st.write(f"**Word Count:** {word_count} words")
        st.write(f"**Analyzed:** {date_str}")
        st.write(f"**Analysis ID:** `{analysis_id}`")
        if result.get("was_truncated"):
            st.caption("Input exceeded 256 subword tokens; XLM-RoBERTa evaluated the first 256 tokens.")
        st.markdown("</div>", unsafe_allow_html=True)

    # E. Explanation, Provisional Score Disclaimer & Dominant Category Status
    col_exp, col_cat = st.columns(2)
    with col_exp:
        st.markdown('<div class="nexus-card">', unsafe_allow_html=True)
        st.markdown("**Model Output Explanation**")
        st.write(result.get("explanation") or (
            f"The NEXUS model classified this article as {pred_label} because its predicted "
            f"probability ({conf:.1%}) exceeded the alternative class."
        ))
        st.markdown("**Provisional Bias Score**")
        st.caption(
            "This score is calculated from the binary classifier's manipulative-class probability "
            "(5 × Manipulative Probability). It is not a prediction from a separately trained regression head."
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with col_cat:
        st.markdown('<div class="nexus-card">', unsafe_allow_html=True)
        st.markdown("**Dominant Bias Category**")
        dom_cat = result.get("dominant_category")
        if dom_cat:
            st.write(dom_cat)
        else:
            st.info("Dominant bias category detection is not currently available.")
        st.markdown("**Model Metadata**")
        st.caption(f"Model: `{result.get('model_version', config.MODEL_VERSION)}`")
        st.markdown("</div>", unsafe_allow_html=True)

    # F. Influential Phrase Highlights / RTL Urdu Article Text
    with st.expander("View Submitted Urdu Text & Influential Span Highlights", expanded=True):
        orig_text = result.get("original_text") or result.get("article_text") or ""
        render_highlighted_urdu_article(orig_text, result.get("explainability"))

    # G. Actions: Download PDF Report & Generate Shareable Link
    st.markdown("---")
    act1, act2 = st.columns(2)

    with act1:
        try:
            pdf_bytes = generate_analysis_pdf(result)
            st.download_button(
                label="Download PDF Report",
                data=pdf_bytes,
                file_name=f"NEXUS_Analysis_{analysis_id}.pdf",
                mime="application/pdf",
                use_container_width=True,
                key=f"pdf_btn_{context_key}_{analysis_id}",
            )
        except Exception as exc:
            st.error(f"PDF generation failed: {exc}")

    with act2:
        if allow_share_creation:
            share_map = st.session_state.setdefault("share_links_cache", {})
            existing_share = share_map.get(analysis_id)

            if st.button(
                "Generate / Copy Shareable Link",
                use_container_width=True,
                key=f"share_btn_{context_key}_{analysis_id}",
            ):
                try:
                    user = st.session_state.get("user")
                    owner_uid = user.get("uid") if (st.session_state.get("auth_role") == "registered" and user) else None
                    id_token = st.session_state.get("id_token") if owner_uid else None
                    share_doc = create_shareable_result(
                        analysis_data=result,
                        analysis_id=analysis_id,
                        owner_uid=owner_uid,
                        id_token=id_token,
                    )
                    share_id = share_doc["share_id"]
                    base = config.DEFAULT_BASE_URL.rstrip("/")
                    share_url = f"{base}/?{urlencode({'share': share_id})}"
                    share_map[analysis_id] = {"share_id": share_id, "url": share_url}
                    existing_share = share_map[analysis_id]
                except Exception as exc:
                    st.error(f"Could not create shareable link: {exc}")

            if existing_share:
                st.success("Shareable link ready — copy the URL below:")
                st.code(existing_share["url"], language=None)
