# Model Checkpoints Folder

Place your exported Google Colab Hugging Face checkpoint folders here (ignored by Git due to ~1.1 GB weight files):

- `models/nexus_hybrid_xlmr/` — Recommended: **Hybrid (`Human + Gemini 4 Hydrogen`)** `xlm-roberta-base` model trained on `NEXUS_LLM_Annotated_1300.csv` (`hybrid_binary_label`) with standard `argmax` (`0.50` threshold).
- `models/nexus_human_neutral_weighted/` — Optional baseline matching the Human-Only argmax run in `SP26SE08_Nexus.docx` (`Accuracy 0.65, Macro F1 0.65`; do **not** deploy the `0.445` threshold).

Each folder should contain the files saved by:
```python
trainer.save_model(SAVE_DIR)
tokenizer.save_pretrained(SAVE_DIR)
```
(i.e., `config.json`, `model.safetensors` or `pytorch_model.bin`, `tokenizer.json`, `sentencepiece.bpe.model`, `special_tokens_map.json`, `tokenizer_config.json`).
