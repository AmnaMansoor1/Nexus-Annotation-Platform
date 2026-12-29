# NEXUS — Public Manipulation Analysis Platform (Platform 2)

Self-contained directory for **Platform 2** (Urdu Public Manipulation Analysis & Comparative Narrative Clustering), kept completely independent of Platform 1 (`frontend/`, `backend/`, Firebase/Vercel configs) so it can be moved into its own repository or deployed separately at any time.

## Portable Directory Structure

```text
public_analysis_platform/
├── .gitignore                 # Travels with folder if separated later; ignores ~1.1GB model weights
├── README.md
├── requirements.txt           # Independent Python dependencies
├── models/                    # Drop exported Colab model folder(s) here (ignored by Git)
│   └── nexus_hybrid_xlmr/     #   config.json, model.safetensors, tokenizer.json, etc.
├── results/                   # Store Colab evaluation reports, confusion matrices, metrics JSON
├── data/                      # Optional local copy/symlink of NEXUS_LLM_Annotated_1300.csv (gitignored)
└── src/
    ├── __init__.py
    └── config.py              # Strictly relative paths from BASE_DIR (zero hard-coded root paths)
```

## Quick Setup (Inside Current Workspace or Standalone)

1. Drop your Colab exported **Hybrid XLM-RoBERTa** model folder (`trainer.save_model(...)` + `tokenizer.save_pretrained(...)`) into `models/nexus_hybrid_xlmr/`.
2. Copy your Colab test metrics / confusion matrices into `results/`.
3. Create an isolated Python virtual environment **inside this folder**:
   ```powershell
   cd public_analysis_platform
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

## Separating Into Its Own Folder / Repository Later

Because every import and path in `src/config.py` resolves relative to `public_analysis_platform/`:
- **Local move:** Simply copy or move `public_analysis_platform/` anywhere (e.g., `D:\Nexus_Public_Analysis_Platform\`)—nothing in Platform 1 breaks, and no paths need editing.
- **Git split:** Run `git subtree split -P public_analysis_platform -b platform2-main` to extract its full Git history into a standalone repository.
