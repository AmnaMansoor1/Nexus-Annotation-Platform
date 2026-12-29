"""Local loader and cache wrapper for the saved NEXUS XLM-RoBERTa model."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import config


def _load_json_if_exists(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def load_nexus_model(model_dir: Path | str | None = None) -> dict:
    """Load tokenizer and sequence classification model strictly from local disk."""
    target_dir = Path(model_dir) if model_dir else config.DEFAULT_MODEL_DIR
    if not target_dir.exists():
        raise FileNotFoundError(
            f"Saved model directory not found at '{target_dir}'. "
            "Please place NEXUS_Hybrid_Model inside public_analysis_platform/models/."
        )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(str(target_dir), local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        str(target_dir),
        local_files_only=True,
    )
    model.to(device)
    model.eval()

    training_cfg = _load_json_if_exists(target_dir / "training_config.json")
    eval_metrics = _load_json_if_exists(target_dir / "evaluation_metrics.json")
    max_length = int(training_cfg.get("max_length", config.MAX_SEQUENCE_LENGTH))

    return {
        "model": model,
        "tokenizer": tokenizer,
        "device": device,
        "device_label": f"CUDA ({torch.cuda.get_device_name(0)})" if device.type == "cuda" else "CPU",
        "model_dir": str(target_dir),
        "max_length": max_length,
        "id2label": {int(k): str(v) for k, v in model.config.id2label.items()},
        "training_config": training_cfg,
        "evaluation_metrics": eval_metrics,
    }


def _make_cached_loader():
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        @st.cache_resource(show_spinner=False)
        def _st_load(model_dir_str: str) -> dict:
            return load_nexus_model(model_dir_str)

        def _wrapper(model_dir: Path | str | None = None) -> dict:
            target_str = str(Path(model_dir) if model_dir else config.DEFAULT_MODEL_DIR)
            if get_script_run_ctx() is not None:
                return _st_load(target_str)
            return load_nexus_model(target_str)

        return _wrapper
    except Exception:
        _fallback_cache: dict[str, dict] = {}

        def _plain_wrapper(model_dir: Path | str | None = None) -> dict:
            target_str = str(Path(model_dir) if model_dir else config.DEFAULT_MODEL_DIR)
            if target_str not in _fallback_cache:
                _fallback_cache[target_str] = load_nexus_model(target_str)
            return _fallback_cache[target_str]

        return _plain_wrapper


get_cached_model = _make_cached_loader()
