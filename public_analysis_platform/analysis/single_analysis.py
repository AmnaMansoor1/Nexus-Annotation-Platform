"""Orchestration layer for Single Article Analysis (validation + inference + explainability)."""

from __future__ import annotations

import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config
from analysis.explainability import compute_word_attributions
from analysis.language_detection import detect_urdu_article
from model.model_loader import get_cached_model
from model.predictor import predict_article
from model.preprocessing import count_words

MIN_WORD_ERROR = "Article is too short for analysis. Please provide at least 50 words."


def validate_submission(article_text: str) -> tuple[bool, str, dict]:
    """Validate word count (>= 50 words) and Urdu language before model inference."""
    text = (article_text or "").strip()
    words = count_words(text)
    if words < config.MIN_WORD_COUNT:
        return False, MIN_WORD_ERROR, {"word_count": words}

    lang_info = detect_urdu_article(text)
    if not lang_info["is_urdu"]:
        return False, lang_info["message"], {"word_count": words, **lang_info}

    return True, "", {"word_count": words, **lang_info}


def run_single_article_analysis(
    article_text: str,
    article_title: str = "",
    include_explainability: bool = True,
    model_bundle: dict | None = None,
) -> dict:
    """Validate, preprocess, run XLM-RoBERTa inference, and optionally compute attributions."""
    is_valid, err_msg, meta = validate_submission(article_text)
    if not is_valid:
        return {
            "ok": False,
            "error": err_msg,
            "validation": meta,
        }

    bundle = model_bundle or get_cached_model()
    prediction = predict_article(
        article_text=article_text,
        article_title=article_title,
        model_bundle=bundle,
    )

    attribution = {"available": False, "top_tokens": [], "word_attributions": []}
    if include_explainability:
        attribution = compute_word_attributions(
            text=prediction["preprocessed_text"],
            model_bundle=bundle,
            target_class=prediction["predicted_class"],
        )

    analysis_id = secrets.token_urlsafe(12)
    analysis_date = datetime.now(timezone.utc).isoformat()

    result = {
        **prediction,
        "analysis_id": analysis_id,
        "analysis_date": analysis_date,
        "analysis_type": "single_article",
        "language_detection": meta,
        "explainability": attribution,
        "top_tokens": attribution.get("top_tokens", []),
    }
    return {"ok": True, "result": result}
