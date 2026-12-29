"""About NEXUS page presenting verified project methodology, metrics, and limitations."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import pandas as pd
import streamlit as st

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config


def render_about_page() -> None:
    """Display verified model, dataset, and framing-vs-factcheck methodology details."""
    st.header("About NEXUS")

    st.markdown(
        """
        <div class="nexus-card">
            <h3>Project Introduction &amp; Research Objective</h3>
            <p>
                <strong>NEXUS</strong> is an AI-assisted Urdu media framing research framework designed
                at COMSATS University Islamabad, Lahore Campus. It investigates whether fine-tuned
                cross-lingual transformers can distinguish <em>Neutral</em> reporting from
                <em>Manipulative</em> framing (e.g., loaded wording, emotional framing, exaggeration,
                selective omission) in native Pakistani Urdu news articles.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="nexus-card">', unsafe_allow_html=True)
        st.markdown("**Model Architecture (`NEXUS_Hybrid_Model`)**")
        st.write("- **Backbone:** `FacebookAI/xlm-roberta-base` (12 encoder layers, 768 hidden size, 250k SentencePiece vocab)")
        st.write("- **Head:** 2-class sequence classification (`0 = Neutral`, `1 = Manipulative`)")
        st.write("- **Sequence Budget:** `max_length = 256` subword tokens")
        st.write("- **Training Hyperparameters:** 3 epochs, AdamW (`lr = 2e-5`, weight decay `0.01`), effective batch size `16`, seed `42`, class-weighted cross-entropy `[0.7453, 1.5190]`")
        st.markdown("</div>", unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="nexus-card">', unsafe_allow_html=True)
        st.markdown("**Dataset & Hybrid Annotation Overview**")
        st.write("- **Curated Urdu Corpus:** Native Pakistani Urdu news, blogs, opinions, and editorials across 8 outlets (1,296–1,300 benchmark articles from 1,500 queued / 15,748 collected).")
        st.write("- **Human Protocol:** 3 independent student raters per article (Neutral / Slightly Manipulative / Highly Manipulative + 6 framing cues).")
        st.write("- **Hybrid Supervision:** Unanimous human consensus retained; 2-vs-1 splits resolved using blind `gemini-4-hydrogen` probability estimates (`cL >= 0.65`).")
        st.markdown("</div>", unsafe_allow_html=True)

    # Load actual saved benchmark artifacts from models/NEXUS_Hybrid_Model/
    st.subheader("Verified Held-Out Evaluation Metrics (N = 130 Test Set)")
    if config.EVAL_METRICS_FILE.exists():
        metrics = json.loads(config.EVAL_METRICS_FILE.read_text(encoding="utf-8"))
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Test Accuracy", f"{metrics.get('accuracy', 0.0) * 100:.2f}%")
        m2.metric("Macro F1", f"{metrics.get('f1_macro', 0.0):.4f}")
        m3.metric("Manipulative F1", f"{metrics.get('f1_manipulative', 0.0):.4f}")
        m4.metric("Macro Recall", f"{metrics.get('recall_macro', 0.0):.4f}")

    if config.CLASSIFICATION_REPORT_FILE.exists():
        df_rep = pd.read_csv(config.CLASSIFICATION_REPORT_FILE, index_col=0)
        st.dataframe(df_rep, use_container_width=True)

    st.warning(
        "**Important Scope & Limitations:** NEXUS detects statistical patterns of potentially "
        "manipulative linguistic framing—it does **not** verify factual truth, fact-check claims, "
        "or prove editorial intent. Because the saved checkpoint has a binary classification head only, "
        "the displayed `Provisional Bias Score (0–5)` is derived as `5 × Manipulative Probability`, "
        "and dominant bias category classification is marked unavailable until trained separately."
    )
