"""Cloud Firestore persistence for Platform 2 (`pa_users`, `pa_analyses`, `pa_shared_results`).

All server-side reads/writes enforce strict user ownership and never store
passwords or expose private account details in public share links.
"""

from __future__ import annotations

import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config
from google.cloud.firestore_v1.base_query import FieldFilter
from database.firebase_config import get_firestore_client, verify_id_token

_PUBLIC_RESULT_ALLOWED_KEYS = {
    "analysis_id",
    "article_title",
    "article_text",
    "word_count",
    "predicted_class",
    "predicted_label",
    "neutral_probability",
    "manipulative_probability",
    "confidence",
    "provisional_bias_score",
    "dominant_category",
    "analysis_date",
    "model_version",
    "analysis_type",
    "explanation",
    "top_tokens",
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _enforce_token_uid(expected_uid: str, id_token: str | None) -> None:
    """Verify Firebase ID token matches `expected_uid` whenever token is provided."""
    if not expected_uid or not isinstance(expected_uid, str):
        raise PermissionError("Authenticated user UID is required for private database access.")
    if id_token is not None:
        decoded = verify_id_token(id_token)
        if decoded.get("uid") != expected_uid:
            raise PermissionError("ID token UID does not match requested user.")


def save_user_profile(
    uid: str,
    full_name: str,
    email: str,
    user_type: str,
    institution: str = "",
    purpose: str = "",
    created_at: str | None = None,
    id_token: str | None = None,
) -> dict:
    """Store user profile in `pa_users/{uid}`. Never accepts or writes password fields."""
    _enforce_token_uid(uid, id_token)
    if user_type not in config.USER_TYPES:
        raise ValueError(f"Invalid user_type '{user_type}'. Expected one of {config.USER_TYPES}.")

    db = get_firestore_client()
    doc_ref = db.collection(config.COLLECTION_USERS).document(uid)
    profile = {
        "uid": uid,
        "full_name": str(full_name).strip(),
        "email": str(email).strip().lower(),
        "user_type": user_type,
        "institution": str(institution or "").strip(),
        "purpose": str(purpose).strip(),
        "created_at": created_at or _utc_now_iso(),
    }
    doc_ref.set(profile, merge=True)
    return profile


def get_user_profile(uid: str, id_token: str | None = None) -> dict | None:
    """Retrieve a user's own profile from `pa_users/{uid}`."""
    _enforce_token_uid(uid, id_token)
    db = get_firestore_client()
    snap = db.collection(config.COLLECTION_USERS).document(uid).get()
    if not snap.exists:
        return None
    data = snap.to_dict() or {}
    data.pop("password", None)
    return data


def save_analysis(
    user_id: str,
    analysis_data: dict,
    id_token: str | None = None,
) -> dict:
    """Save a completed single-article analysis under `pa_analyses/{analysis_id}`."""
    _enforce_token_uid(user_id, id_token)

    analysis_id = str(analysis_data.get("analysis_id") or secrets.token_urlsafe(12))
    record = {
        "analysis_id": analysis_id,
        "user_id": user_id,
        "article_title": str(analysis_data.get("article_title") or "Untitled Urdu Article"),
        "article_text": str(analysis_data.get("original_text") or analysis_data.get("article_text") or ""),
        "word_count": int(analysis_data.get("word_count", 0)),
        "predicted_class": int(analysis_data["predicted_class"]),
        "predicted_label": str(analysis_data["predicted_label"]),
        "neutral_probability": float(analysis_data["neutral_probability"]),
        "manipulative_probability": float(analysis_data["manipulative_probability"]),
        "confidence": float(analysis_data["confidence"]),
        "provisional_bias_score": float(analysis_data["provisional_bias_score"]),
        "dominant_category": analysis_data.get("dominant_category"),
        "analysis_date": str(analysis_data.get("analysis_date") or _utc_now_iso()),
        "model_version": str(analysis_data.get("model_version") or config.MODEL_VERSION),
        "analysis_type": str(analysis_data.get("analysis_type") or "single_article"),
        "explanation": str(analysis_data.get("explanation") or ""),
        "top_tokens": analysis_data.get("top_tokens", []),
    }

    db = get_firestore_client()
    db.collection(config.COLLECTION_ANALYSES).document(analysis_id).set(record)
    return record


def get_user_analyses(
    user_id: str,
    id_token: str | None = None,
    limit: int = 200,
) -> list[dict]:
    """Return all saved analyses belonging strictly to `user_id`, newest first."""
    _enforce_token_uid(user_id, id_token)
    db = get_firestore_client()
    query = db.collection(config.COLLECTION_ANALYSES).where(
        filter=FieldFilter("user_id", "==", user_id)
    )
    results = []
    for snap in query.stream():
        item = snap.to_dict() or {}
        if item.get("user_id") == user_id:
            results.append(item)

    results.sort(key=lambda r: str(r.get("analysis_date", "")), reverse=True)
    return results[:limit]


def get_analysis_by_id(
    analysis_id: str,
    requesting_user_id: str,
    id_token: str | None = None,
) -> dict | None:
    """Fetch a private analysis only if `requesting_user_id` is its verified owner."""
    _enforce_token_uid(requesting_user_id, id_token)
    if not analysis_id:
        return None

    db = get_firestore_client()
    snap = db.collection(config.COLLECTION_ANALYSES).document(analysis_id).get()
    if not snap.exists:
        return None
    data = snap.to_dict() or {}
    if data.get("user_id") != requesting_user_id:
        raise PermissionError("Access denied: you cannot view another user's private analysis.")
    return data


def _sanitize_public_result(result: dict) -> dict:
    """Extract only intentionally shared fields; never include UID, email, or account info."""
    sanitized = {}
    for key in _PUBLIC_RESULT_ALLOWED_KEYS:
        if key in result:
            sanitized[key] = result[key]
    if "article_text" not in sanitized and "original_text" in result:
        sanitized["article_text"] = str(result["original_text"])
    return sanitized


def create_shareable_result(
    analysis_data: dict,
    analysis_id: str | None = None,
    owner_uid: str | None = None,
    id_token: str | None = None,
) -> dict:
    """Create a public shareable snapshot in `pa_shared_results/{share_id}`.

    Works for both registered-user saved analyses (verifying ownership when `owner_uid`
    is provided) and Guest single-article analyses without storing any user identity.
    """
    if owner_uid is not None:
        _enforce_token_uid(owner_uid, id_token)
        if analysis_data.get("user_id") and analysis_data.get("user_id") != owner_uid:
            raise PermissionError("Cannot share another user's private analysis.")

    share_id = secrets.token_urlsafe(18)
    resolved_analysis_id = str(
        analysis_id or analysis_data.get("analysis_id") or secrets.token_urlsafe(12)
    )
    public_payload = _sanitize_public_result(
        {**analysis_data, "analysis_id": resolved_analysis_id}
    )

    doc_data = {
        "share_id": share_id,
        "analysis_id": resolved_analysis_id,
        "public_result": public_payload,
        "created_at": _utc_now_iso(),
        "is_active": True,
    }
    db = get_firestore_client()
    db.collection(config.COLLECTION_SHARED_RESULTS).document(share_id).set(doc_data)
    return doc_data


def get_shared_result(share_id: str) -> dict | None:
    """Fetch an active shared result by unpredictable `share_id` (public view)."""
    if not share_id or not isinstance(share_id, str):
        return None
    db = get_firestore_client()
    snap = db.collection(config.COLLECTION_SHARED_RESULTS).document(share_id.strip()).get()
    if not snap.exists:
        return None
    data = snap.to_dict() or {}
    if not data.get("is_active", False):
        return None
    # Defense-in-depth strip of any private keys before returning to public page
    pub = _sanitize_public_result(data.get("public_result") or {})
    return {
        "share_id": data.get("share_id"),
        "analysis_id": data.get("analysis_id"),
        "public_result": pub,
        "created_at": data.get("created_at"),
        "is_active": True,
    }
