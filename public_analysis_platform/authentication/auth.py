"""Firebase Authentication integration for Streamlit (Platform 2).

Uses Firebase Identity Toolkit REST API for email/password authentication paired
with Firebase Admin SDK server-side ID token verification and Firestore `pa_users`
profiles. Allows any valid email domain; never stores plain-text passwords.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
import requests

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config
from database.firebase_config import get_firebase_auth, verify_id_token
from database.firestore import get_user_profile, save_user_profile

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

_FIREBASE_AUTH_ERROR_MAP = {
    "EMAIL_EXISTS": "An account with this email address already exists. Please log in instead.",
    "INVALID_EMAIL": "Please enter a valid email address.",
    "WEAK_PASSWORD": "Password is too weak. Please use at least 6 characters.",
    "EMAIL_NOT_FOUND": "No account found with this email address.",
    "INVALID_PASSWORD": "Incorrect password. Please try again.",
    "INVALID_LOGIN_CREDENTIALS": "Invalid email or password. Please check your credentials.",
    "USER_DISABLED": "This account has been disabled.",
    "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many failed login attempts. Please wait a few minutes and try again.",
}


def validate_email_format(email: str) -> tuple[bool, str]:
    cleaned = (email or "").strip().lower()
    if not cleaned:
        return False, "Email address is required."
    if not _EMAIL_RE.match(cleaned):
        return False, "Please enter a valid email address (e.g., name@example.com)."
    return True, cleaned


def validate_password(password: str, confirm_password: str | None = None) -> tuple[bool, str]:
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if confirm_password is not None and password != confirm_password:
        return False, "Password and confirm password do not match."
    return True, ""


def _friendly_auth_error(raw_code: str) -> str:
    clean_code = raw_code.split(":")[0].strip()
    return _FIREBASE_AUTH_ERROR_MAP.get(clean_code, f"Authentication error: {raw_code}")


def _set_st_session(user_dict: dict | None, role: str) -> None:
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        if get_script_run_ctx() is None:
            return
        if user_dict is None:
            st.session_state["auth_role"] = role
            st.session_state["user"] = None
            st.session_state["id_token"] = None
        else:
            st.session_state["auth_role"] = "registered"
            st.session_state["user"] = user_dict
            st.session_state["id_token"] = user_dict.get("id_token")
    except Exception:
        pass


def register_user(
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
    user_type: str,
    institution: str = "",
    purpose: str = "",
) -> dict:
    """Register a user in Firebase Auth and save questionnaire metadata to `pa_users/{uid}`."""
    if not (full_name or "").strip():
        return {"success": False, "error": "Full name is required."}

    ok_email, email_or_err = validate_email_format(email)
    if not ok_email:
        return {"success": False, "error": email_or_err}
    clean_email = email_or_err

    ok_pw, pw_err = validate_password(password, confirm_password)
    if not ok_pw:
        return {"success": False, "error": pw_err}

    if user_type not in config.USER_TYPES:
        return {"success": False, "error": f"Please select a valid user type ({', '.join(config.USER_TYPES)})."}
    if not (purpose or "").strip():
        return {"success": False, "error": "Please state your purpose for using NEXUS."}

    web_cfg = config.get_firebase_web_config()
    api_key = web_cfg.get("api_key", "")
    if not api_key:
        return {"success": False, "error": "Firebase Web API Key is not configured."}

    endpoint = f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={api_key}"
    try:
        resp = requests.post(
            endpoint,
            json={
                "email": clean_email,
                "password": password,
                "returnSecureToken": True,
            },
            timeout=15,
        )
        payload = resp.json()
        if resp.status_code != 200:
            err_msg = payload.get("error", {}).get("message", "SIGNUP_FAILED")
            return {"success": False, "error": _friendly_auth_error(err_msg)}

        id_token = payload["idToken"]
        decoded = verify_id_token(id_token)
        uid = decoded["uid"]

        # Update displayName in Firebase Auth cleanly
        auth_mod, fb_app = get_firebase_auth()
        try:
            auth_mod.update_user(uid, display_name=full_name.strip(), app=fb_app)
        except Exception:
            pass

        profile = save_user_profile(
            uid=uid,
            full_name=full_name.strip(),
            email=clean_email,
            user_type=user_type,
            institution=institution.strip(),
            purpose=purpose.strip(),
            id_token=id_token,
        )
        return {
            "success": True,
            "uid": uid,
            "email": clean_email,
            "profile": profile,
            "message": "Registration successful! Please log in with your credentials.",
        }
    except Exception as exc:
        return {"success": False, "error": f"Registration failed: {exc}"}


def login_user(email: str, password: str) -> dict:
    """Authenticate credentials via Firebase Auth, verify ID token server-side, and load profile."""
    ok_email, email_or_err = validate_email_format(email)
    if not ok_email:
        return {"success": False, "error": email_or_err}
    clean_email = email_or_err

    if not password:
        return {"success": False, "error": "Password is required."}

    web_cfg = config.get_firebase_web_config()
    api_key = web_cfg.get("api_key", "")
    if not api_key:
        return {"success": False, "error": "Firebase Web API Key is not configured."}

    endpoint = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={api_key}"
    try:
        resp = requests.post(
            endpoint,
            json={
                "email": clean_email,
                "password": password,
                "returnSecureToken": True,
            },
            timeout=15,
        )
        payload = resp.json()
        if resp.status_code != 200:
            err_msg = payload.get("error", {}).get("message", "INVALID_LOGIN_CREDENTIALS")
            return {"success": False, "error": _friendly_auth_error(err_msg)}

        id_token = payload["idToken"]
        decoded = verify_id_token(id_token)
        uid = decoded["uid"]

        profile = get_user_profile(uid=uid, id_token=id_token)
        if profile is None:
            profile = {
                "uid": uid,
                "email": decoded.get("email", clean_email),
                "full_name": decoded.get("name") or clean_email.split("@")[0],
                "user_type": "Researcher",
                "institution": "",
                "purpose": "",
            }

        session_user = {
            **profile,
            "uid": uid,
            "id_token": id_token,
        }
        _set_st_session(session_user, role="registered")
        return {"success": True, "user": session_user}
    except Exception as exc:
        return {"success": False, "error": f"Login failed: {exc}"}


def logout_user() -> None:
    """Clear authenticated session state cleanly."""
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        if get_script_run_ctx() is None:
            return
        for k in ("user", "id_token", "current_result", "selected_history_result", "share_info"):
            st.session_state.pop(k, None)
        st.session_state["auth_role"] = "landing"
    except Exception:
        pass
