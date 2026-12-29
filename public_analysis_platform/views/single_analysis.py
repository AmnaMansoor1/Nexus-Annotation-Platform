"""Single Article Analysis submission & results page."""

from __future__ import annotations

import sys
from pathlib import Path
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from analysis.single_analysis import run_single_article_analysis
from components.result_cards import render_analysis_results
from database.firestore import save_analysis
from model.preprocessing import count_words


def _clear_submission_state() -> None:
    st.session_state["sa_title_input"] = ""
    st.session_state["sa_text_input"] = ""
    st.session_state.pop("current_result", None)
    st.session_state.pop("sa_validation_error", None)
    st.session_state.pop("sa_save_status", None)


def render_single_analysis_page() -> None:
    """Render Urdu article submission form, live word counter, validation, and results."""
    st.header("Single Article Analysis")
    st.caption(
        "Paste an Urdu news article (minimum 50 words) to evaluate neutral vs. manipulative "
        "framing using our fine-tuned XLM-RoBERTa classifier."
    )

    if st.session_state.get("auth_role", "landing") == "landing":
        st.session_state["auth_role"] = "guest"

    if "sa_title_input" not in st.session_state:
        st.session_state["sa_title_input"] = ""
    if "sa_text_input" not in st.session_state:
        st.session_state["sa_text_input"] = ""
    if "is_analyzing" not in st.session_state:
        st.session_state["is_analyzing"] = False

    st.text_input(
        "Article Title (optional)",
        key="sa_title_input",
        placeholder="Enter the Urdu headline or article title...",
    )

    article_text = st.text_area(
        "Urdu Article Text *",
        key="sa_text_input",
        height=240,
        placeholder="یہاں اردو خبر یا مضمون کا متن درج کریں (کم از کم 50 الفاظ)۔...",
    )

    words = count_words(article_text)
    if words == 0:
        st.caption("Word count: **0 words** (minimum 50 words required)")
    elif words < 50:
        st.caption(f"Word count: **{words} words** ({50 - words} more words needed)")
    else:
        st.caption(f"Word count: **{words} words** (ready for analysis)")

    include_explain = st.checkbox(
        "Compute token influence highlights (Input × Gradient attribution)",
        value=True,
        help="Highlights words with strongest local gradient influence toward the predicted class.",
    )

    col_run, col_clear = st.columns([2, 1])
    with col_run:
        analyze_clicked = st.button(
            "Analyze Article",
            type="primary",
            use_container_width=True,
            disabled=st.session_state.get("is_analyzing", False),
            key="sa_analyze_btn",
        )
    with col_clear:
        st.button(
            "Clear",
            use_container_width=True,
            on_click=_clear_submission_state,
            key="sa_clear_btn",
        )

    if analyze_clicked:
        st.session_state["is_analyzing"] = True
        st.session_state.pop("sa_validation_error", None)
        st.session_state.pop("sa_save_status", None)

        try:
            with st.spinner("Analyzing your article using NEXUS AI..."):
                outcome = run_single_article_analysis(
                    article_text=article_text,
                    article_title=st.session_state.get("sa_title_input", ""),
                    include_explainability=include_explain,
                )

            if not outcome.get("ok"):
                st.session_state["sa_validation_error"] = outcome.get("error", "Invalid submission.")
                st.session_state.pop("current_result", None)
            else:
                result = outcome["result"]
                st.session_state["current_result"] = result

                # Save strictly for registered users; never persist guest runs to private history
                role = st.session_state.get("auth_role")
                user = st.session_state.get("user")
                id_token = st.session_state.get("id_token")
                if role == "registered" and user and user.get("uid"):
                    try:
                        saved = save_analysis(
                            user_id=user["uid"],
                            analysis_data=result,
                            id_token=id_token,
                        )
                        result["analysis_id"] = saved["analysis_id"]
                        st.session_state["sa_save_status"] = ("success", "Analysis saved to your private history.")
                    except Exception as db_exc:
                        st.session_state["sa_save_status"] = (
                            "warning",
                            f"Prediction completed, but saving to Firestore failed: {db_exc}",
                        )
                else:
                    st.session_state["sa_save_status"] = (
                        "info",
                        "Guest mode: result is displayed below and ready for PDF/share export, "
                        "and is not saved to any private account history.",
                    )
        except Exception as exc:
            st.session_state["sa_validation_error"] = f"Inference failed: {exc}"
        finally:
            st.session_state["is_analyzing"] = False

    if st.session_state.get("sa_validation_error"):
        st.error(st.session_state["sa_validation_error"])

    save_status = st.session_state.get("sa_save_status")
    if save_status:
        level, msg = save_status
        getattr(st, level)(msg)

    current_result = st.session_state.get("current_result")
    if current_result:
        st.markdown("---")
        render_analysis_results(current_result, allow_share_creation=True, context_key="live")
