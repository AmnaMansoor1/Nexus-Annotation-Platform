"""Urdu text preprocessing consistent with XLM-RoBERTa training."""

from __future__ import annotations

import html
import re
import unicodedata

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_CONTROL_CHARS_RE = re.compile(r"[\ufeff\u200b\u200e\u200f\u202a-\u202e\x00-\x08\x0b\x0c\x0e-\x1f]")
_WHITESPACE_RE = re.compile(r"\s+")


def preprocess_urdu_text(text: str) -> str:
    """Clean HTML/whitespace artifacts while preserving Urdu characters and punctuation.

    Do not strip stopwords, stem, or lemmatize so inference matches the saved
    XLM-RoBERTa model's training distribution (`display_text`).
    """
    if not text:
        return ""
    cleaned = html.unescape(str(text))
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)
    cleaned = unicodedata.normalize("NFC", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def count_words(text: str) -> int:
    """Count whitespace-delimited words after normalizing whitespace."""
    if not text:
        return 0
    return len(re.findall(r"\S+", text.strip()))
