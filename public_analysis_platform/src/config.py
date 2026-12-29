"""Portable path configuration for NEXUS Platform 2.

All paths resolve relative to this subfolder so `public_analysis_platform/`
can be moved or extracted into its own repository without code changes.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
RESULTS_DIR = BASE_DIR / "results"
DATA_DIR = BASE_DIR / "data"

DEFAULT_HYBRID_MODEL_DIR = MODELS_DIR / "nexus_hybrid_xlmr"
FALLBACK_HUMAN_MODEL_DIR = MODELS_DIR / "nexus_human_neutral_weighted"

MAX_SEQUENCE_LENGTH = 256
MIN_ANALYSIS_WORDS = 50
LABELS = {0: "Neutral", 1: "Manipulative"}
