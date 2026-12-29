"""Single-article inference using the fine-tuned NEXUS XLM-RoBERTa classifier."""

from __future__ import annotations

import sys
import time
from pathlib import Path
import numpy as np
import torch

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config
from analysis.bias_scoring import (
    calculate_provisional_bias_score,
    get_dominant_bias_category,
)
from model.model_loader import get_cached_model
from model.preprocessing import count_words, preprocess_urdu_text


def predict_article(
    article_text: str,
    article_title: str = "",
    model_bundle: dict | None = None,
) -> dict:
    """Run preprocessing + genuine XLM-RoBERTa forward inference on one Urdu article.

    Note: The saved `NEXUS_Hybrid_Model` was trained directly on standardized
    Urdu article body text (`display_text`). `article_title` is preserved for
    display, metadata, history, and PDF reporting, while preprocessed `article_text`
    is tokenized cleanly with `max_length=256`.
    """
    t0 = time.perf_counter()
    bundle = model_bundle or get_cached_model()
    cleaned_text = preprocess_urdu_text(article_text)
    if not cleaned_text:
        raise ValueError("Article text is empty after preprocessing.")

    tokenizer = bundle["tokenizer"]
    model = bundle["model"]
    device = bundle["device"]
    max_length = int(bundle.get("max_length", config.MAX_SEQUENCE_LENGTH))
    id2label = bundle.get("id2label", config.LABELS)

    encoded = tokenizer(
        cleaned_text,
        truncation=True,
        max_length=max_length,
        padding=False,
        return_tensors="pt",
    )
    token_count = int(encoded["input_ids"].shape[1])
    model_inputs = {k: v.to(device) for k, v in encoded.items()}

    with torch.inference_mode():
        outputs = model(**model_inputs)
        logits = outputs.logits
        probs = torch.softmax(logits, dim=-1).squeeze(0).detach().cpu().numpy()

    neutral_prob = float(probs[0])
    manipulative_prob = float(probs[1])
    predicted_class = int(np.argmax(probs))
    predicted_label = id2label.get(predicted_class, config.LABELS[predicted_class])
    confidence = float(probs[predicted_class])

    bias_info = calculate_provisional_bias_score(manipulative_prob)
    category_info = get_dominant_bias_category()
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        "article_title": article_title.strip() if article_title else "Untitled Urdu Article",
        "original_text": article_text,
        "preprocessed_text": cleaned_text,
        "word_count": count_words(article_text),
        "token_count": token_count,
        "was_truncated": count_words(cleaned_text) > max_length or token_count >= max_length,
        "predicted_class": predicted_class,
        "predicted_label": predicted_label,
        "neutral_probability": neutral_prob,
        "manipulative_probability": manipulative_prob,
        "confidence": confidence,
        "provisional_bias_score": bias_info["score"],
        "bias_score_info": bias_info,
        "dominant_category": None,
        "dominant_category_info": category_info,
        "model_version": config.MODEL_VERSION,
        "device": bundle.get("device_label", "CPU"),
        "inference_time_ms": latency_ms,
        "explanation": (
            f"The NEXUS model classified this article as {predicted_label} because its "
            f"predicted probability for {predicted_label} ({confidence:.1%}) was higher "
            f"than for {id2label[1 - predicted_class]} ({float(probs[1 - predicted_class]):.1%}). "
            "This output reflects binary framing model confidence, not an automated fact-check."
        ),
    }
