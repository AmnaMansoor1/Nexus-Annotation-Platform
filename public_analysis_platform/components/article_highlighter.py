"""RTL Urdu text rendering with genuine model gradient-attribution highlights."""

from __future__ import annotations

import html
import streamlit as st


def render_highlighted_urdu_article(
    original_text: str,
    explainability: dict | None,
) -> None:
    """Display Urdu text in RTL, highlighting genuinely attributed words if available."""
    if explainability and explainability.get("available") and explainability.get("word_attributions"):
        items = explainability["word_attributions"]
        spans_html: list[str] = []
        for item in items:
            safe_word = html.escape(item["word"])
            score = float(item.get("score", 0.0))
            if item.get("covered") and score >= 0.28:
                alpha = min(0.55, 0.16 + 0.40 * score)
                spans_html.append(
                    f'<span title="Model influence: {score:+.2f}" '
                    f'style="background-color: rgba(234, 88, 12, {alpha:.2f}); '
                    f'border-bottom: 2px solid #c2410c; padding: 1px 4px; border-radius: 4px;">'
                    f"{safe_word}</span>"
                )
            else:
                spans_html.append(safe_word)
        body_html = " ".join(spans_html)
        st.markdown(f'<div class="urdu-rtl-box" dir="rtl">{body_html}</div>', unsafe_allow_html=True)
        st.caption(
            f"**Attribution method:** {explainability.get('method', 'Input × Gradient')}. "
            + str(explainability.get("disclaimer", ""))
        )
    else:
        safe_orig = html.escape(original_text or "")
        st.markdown(f'<div class="urdu-rtl-box" dir="rtl">{safe_orig}</div>', unsafe_allow_html=True)
        if explainability and explainability.get("reason"):
            st.caption(explainability["reason"])
        else:
            st.caption("Token-level influence highlighting is unavailable for this entry.")
