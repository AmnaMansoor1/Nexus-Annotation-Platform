"""Provisional bias score derivation and future regression-head hook."""

from __future__ import annotations


def calculate_provisional_bias_score(manipulative_probability: float) -> dict:
    """Compute Provisional Bias Score on [0.0, 5.0] from Manipulative probability.

    Separated cleanly so a separately trained regression head (0.0-5.0)
    can be plugged in later without altering UI or persistence contracts.
    """
    clamped = max(0.0, min(1.0, float(manipulative_probability)))
    score = round(5.0 * clamped, 2)
    return {
        "score": score,
        "scale_max": 5.0,
        "label": "Provisional Bias Score",
        "is_regression_head": False,
        "explanation": (
            "This score is calculated from the binary classifier's manipulative-class "
            "probability (5 × Manipulative Probability). It is not a prediction from a "
            "separately trained regression head."
        ),
    }


def get_dominant_bias_category() -> dict:
    """Placeholder hook for 4-class category classification (not trained yet)."""
    return {
        "available": False,
        "category": None,
        "message": "Dominant bias category detection is not currently available.",
    }
