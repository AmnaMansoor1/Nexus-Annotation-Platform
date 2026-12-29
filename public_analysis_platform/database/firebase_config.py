"""Firebase Admin & Web API configuration for NEXUS Platform 2.

Reuses the existing Firebase project (`fypresponse-collection`) without creating
duplicate projects or exposing service-account keys to client folders.
"""

from __future__ import annotations

import sys
from pathlib import Path
import firebase_admin
from firebase_admin import auth as admin_auth, credentials, firestore

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config


def initialize_firebase():
    """Initialize and return the singleton Firebase Admin app for `fypresponse-collection`."""
    try:
        return firebase_admin.get_app("nexus_pa")
    except ValueError:
        pass

    # If a default app already exists with matching project, reuse or register named app
    cred_source = config.resolve_service_account_source()
    web_cfg = config.get_firebase_web_config()
    options = {"projectId": web_cfg["project_id"]}

    if isinstance(cred_source, Path):
        cred = credentials.Certificate(str(cred_source))
        return firebase_admin.initialize_app(cred, options=options, name="nexus_pa")
    if isinstance(cred_source, dict):
        cred = credentials.Certificate(cred_source)
        return firebase_admin.initialize_app(cred, options=options, name="nexus_pa")

    # Fallback to Application Default Credentials if configured in cloud environment
    try:
        cred = credentials.ApplicationDefault()
        return firebase_admin.initialize_app(cred, options=options, name="nexus_pa")
    except Exception as exc:
        raise RuntimeError(
            "Firebase credentials not found. Set FIREBASE_SERVICE_ACCOUNT_PATH in `.env` "
            "or `[firebase_service_account]` in Streamlit secrets."
        ) from exc


def get_firestore_client():
    """Return the Cloud Firestore client for the initialized Firebase app."""
    app = initialize_firebase()
    return firestore.client(app=app)


def get_firebase_auth():
    """Return the Firebase Admin Auth module bound to the initialized app."""
    return admin_auth, initialize_firebase()


def verify_id_token(id_token: str) -> dict:
    """Verify a Firebase ID token on the trusted server side and return claims."""
    if not id_token or not isinstance(id_token, str):
        raise ValueError("Missing Firebase ID token.")
    auth_mod, app = get_firebase_auth()
    # Allow small clock skew (10s) so newly minted Identity Toolkit tokens verify reliably.
    return auth_mod.verify_id_token(id_token, app=app, clock_skew_seconds=10)
