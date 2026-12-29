"""Central configuration for NEXUS Public Analysis Platform (Platform 2).

Resolves all paths relative to `public_analysis_platform/` so the folder
can run either inside the parent workspace or as a standalone repository.
"""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import dotenv_values, load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load local .env first (without overwriting already-set process env vars)
_local_env = BASE_DIR / ".env"
if _local_env.exists():
    load_dotenv(_local_env, override=False)

# Paths
MODELS_DIR = BASE_DIR / "models"
DEFAULT_MODEL_DIR = Path(os.getenv("NEXUS_MODEL_DIR", str(MODELS_DIR / "NEXUS_Hybrid_Model")))
if not DEFAULT_MODEL_DIR.is_absolute():
    DEFAULT_MODEL_DIR = (BASE_DIR / DEFAULT_MODEL_DIR).resolve()

RESULTS_DIR = BASE_DIR / "results"
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"

# Inference & validation constants (aligned with training_config.json)
MAX_SEQUENCE_LENGTH = 256
MIN_WORD_COUNT = 50
MODEL_VERSION = "NEXUS_Hybrid_Model (XLM-RoBERTa-base v1)"
LABELS = {0: "Neutral", 1: "Manipulative"}

# Share link base URL
DEFAULT_BASE_URL = os.getenv("NEXUS_BASE_URL", "http://localhost:8501")

# Allowed user types for registration questionnaire
USER_TYPES = ["Student", "Researcher", "Journalist", "General Public", "Other"]

# Verified benchmark metrics for About / Evaluation displays (populated from saved artifacts)
EVAL_METRICS_FILE = DEFAULT_MODEL_DIR / "evaluation_metrics.json"
TRAINING_CONFIG_FILE = DEFAULT_MODEL_DIR / "training_config.json"
CLASSIFICATION_REPORT_FILE = DEFAULT_MODEL_DIR / "classification_report.csv"
CONFUSION_MATRIX_FILE = DEFAULT_MODEL_DIR / "confusion_matrix.csv"

# Firestore collection names isolated for Platform 2
COLLECTION_USERS = "pa_users"
COLLECTION_ANALYSES = "pa_analyses"
COLLECTION_SHARED_RESULTS = "pa_shared_results"


def _read_st_secret(key: str, section: str | None = None) -> str | None:
    """Safely read from Streamlit secrets if running inside Streamlit."""
    try:
        import streamlit as st
        if section and section in st.secrets and key in st.secrets[section]:
            return str(st.secrets[section][key])
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        return None
    return None


def _read_monorepo_frontend_env() -> dict[str, str]:
    """Fallback reader for parent workspace frontend/.env when running in-repo."""
    candidate = BASE_DIR.parent / "frontend" / ".env"
    if candidate.exists():
        raw = dotenv_values(candidate)
        return {k: str(v) for k, v in raw.items() if v is not None}
    return {}


def get_firebase_web_config() -> dict[str, str]:
    """Resolve Firebase Web configuration (API key, project ID) without hardcoding keys."""
    fe_env = _read_monorepo_frontend_env()
    project_id = (
        os.getenv("FIREBASE_PROJECT_ID")
        or _read_st_secret("FIREBASE_PROJECT_ID")
        or _read_st_secret("project_id", section="firebase")
        or fe_env.get("VITE_FIREBASE_PROJECT_ID")
        or "fypresponse-collection"
    )
    web_api_key = (
        os.getenv("FIREBASE_WEB_API_KEY")
        or _read_st_secret("FIREBASE_WEB_API_KEY")
        or _read_st_secret("api_key", section="firebase_web")
        or fe_env.get("VITE_FIREBASE_API_KEY")
        or ""
    )
    auth_domain = (
        os.getenv("FIREBASE_AUTH_DOMAIN")
        or _read_st_secret("FIREBASE_AUTH_DOMAIN")
        or fe_env.get("VITE_FIREBASE_AUTH_DOMAIN")
        or f"{project_id}.firebaseapp.com"
    )
    return {
        "project_id": project_id,
        "api_key": web_api_key,
        "auth_domain": auth_domain,
    }


def resolve_service_account_source() -> Path | dict | None:
    """Locate Firebase Admin credentials from Streamlit secrets, env var, or parent repo."""
    # 1. Streamlit secrets dict under [firebase_service_account]
    try:
        import streamlit as st
        if "firebase_service_account" in st.secrets:
            return dict(st.secrets["firebase_service_account"])
    except Exception:
        pass

    # 2. Explicit env var path
    env_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if env_path:
        p = Path(env_path)
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        if p.exists():
            return p

    # 3. Local private/ or root service account outside public frontend
    for candidate in (
        BASE_DIR / "service-account.json",
        BASE_DIR.parent / "service-account.json",
    ):
        if candidate.exists():
            return candidate
    return None
