"""Language detection tailored for native Urdu news articles.

Combines `langdetect` statistical profiling with Perso-Arabic / Urdu Unicode
script checks so authentic Urdu articles containing English proper nouns,
acronyms (e.g., IMF, UN), or numbers are accepted reliably, while English
or Roman-script submissions are rejected cleanly.
"""

from __future__ import annotations

import re
from langdetect import DetectorFactory, LangDetectException, detect_langs

DetectorFactory.seed = 0

_ARABIC_SCRIPT_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_URDU_DISTINCT_RE = re.compile(r"[ٹڈڑںہھےپچژگکیھ]")

NON_URDU_ERROR_MESSAGE = "Please submit an Urdu article for analysis."


def detect_urdu_article(text: str) -> dict:
    """Validate whether `text` is predominantly written in Urdu script."""
    if not text or not text.strip():
        return {
            "is_urdu": False,
            "detected_lang": "unknown",
            "arabic_script_ratio": 0.0,
            "languages": [],
            "message": NON_URDU_ERROR_MESSAGE,
        }

    alpha_chars = [ch for ch in text if ch.isalpha()]
    arabic_chars = _ARABIC_SCRIPT_RE.findall(text)
    urdu_distinct = _URDU_DISTINCT_RE.findall(text)

    arabic_ratio = len(arabic_chars) / max(len(alpha_chars), 1)
    has_urdu_script = len(arabic_chars) >= 20 and len(urdu_distinct) >= 3

    detected_primary = "unknown"
    lang_scores: list[tuple[str, float]] = []
    try:
        langs = detect_langs(text[:3000])
        lang_scores = [(entry.lang, float(entry.prob)) for entry in langs]
        if lang_scores:
            detected_primary = lang_scores[0][0]
    except LangDetectException:
        detected_primary = "unknown"

    has_ur_profile = any(lang == "ur" and prob >= 0.20 for lang, prob in lang_scores)

    # Accept genuine Urdu even with embedded English names/numbers/acronyms
    is_urdu = (
        (detected_primary == "ur" and arabic_ratio >= 0.25)
        or (has_urdu_script and arabic_ratio >= 0.40)
        or (has_urdu_script and has_ur_profile and arabic_ratio >= 0.30)
    )

    return {
        "is_urdu": bool(is_urdu),
        "detected_lang": detected_primary,
        "arabic_script_ratio": round(arabic_ratio, 4),
        "languages": lang_scores,
        "message": "" if is_urdu else NON_URDU_ERROR_MESSAGE,
    }
