"""Genuine gradient-based token/word attribution for XLM-RoBERTa Urdu inputs.

Uses Input x Gradient over word embeddings targeted at the predicted class logit
and maps subword character offsets back to contiguous words in `preprocessed_text`.
No random or heuristic phrase selection is performed; attributions reflect strictly
the model's local input-gradient sensitivity.
"""

from __future__ import annotations

import re
import torch


def compute_word_attributions(
    text: str,
    model_bundle: dict,
    target_class: int | None = None,
    max_words: int = 80,
) -> dict:
    """Compute Input x Gradient word-level influence scores on preprocessed Urdu text."""
    try:
        tokenizer = model_bundle["tokenizer"]
        model = model_bundle["model"]
        device = model_bundle["device"]
        max_length = int(model_bundle.get("max_length", 256))

        encoded = tokenizer(
            text,
            truncation=True,
            max_length=max_length,
            padding=False,
            return_offsets_mapping=True,
            return_tensors="pt",
        )
        offsets = encoded.pop("offset_mapping").squeeze(0).tolist()
        input_ids = encoded["input_ids"].to(device)
        attention_mask = encoded["attention_mask"].to(device)

        embed_layer = model.get_input_embeddings()
        with torch.no_grad():
            logits_ref = model(input_ids=input_ids, attention_mask=attention_mask).logits
            pred_cls = int(torch.argmax(logits_ref, dim=-1).item()) if target_class is None else int(target_class)

        model.zero_grad(set_to_none=True)
        embeds = embed_layer(input_ids).detach().clone().requires_grad_(True)
        outputs = model(inputs_embeds=embeds, attention_mask=attention_mask)
        target_logit = outputs.logits[0, pred_cls]
        grads = torch.autograd.grad(target_logit, embeds, retain_graph=False)[0]

        # Signed dot product summed across embedding dim, then normalized per sequence
        token_scores = (embeds * grads).sum(dim=-1).squeeze(0).detach().cpu().tolist()
        model.zero_grad(set_to_none=True)

        # Group subword token spans back into whitespace-delimited words
        words_with_spans = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", text)]
        word_scores = []
        raw_vals = []

        for word, w_start, w_end in words_with_spans:
            score_sum = 0.0
            covered = False
            for t_idx, (t_start, t_end) in enumerate(offsets):
                if t_start == 0 and t_end == 0:
                    continue
                if t_end > w_start and t_start < w_end:
                    score_sum += float(token_scores[t_idx])
                    covered = True
            if covered:
                raw_vals.append(abs(score_sum))
            word_scores.append((word, w_start, w_end, score_sum, covered))

        max_abs = max(raw_vals) if raw_vals else 1.0
        if max_abs <= 1e-12:
            return {
                "available": False,
                "target_class": pred_cls,
                "word_attributions": [],
                "top_tokens": [],
                "method": "Input × Gradient",
                "reason": "Attributions were near zero for this sequence.",
            }

        items = []
        for word, w_start, w_end, score_sum, covered in word_scores:
            norm = (score_sum / max_abs) if covered else 0.0
            items.append(
                {
                    "word": word,
                    "start": w_start,
                    "end": w_end,
                    "raw_score": score_sum,
                    "score": round(norm, 4),
                    "covered": covered,
                }
            )

        # Extract highest positive-contributing words toward target_class
        positive = sorted([w for w in items if w["covered"] and w["score"] > 0.25], key=lambda x: x["score"], reverse=True)
        return {
            "available": True,
            "target_class": pred_cls,
            "word_attributions": items,
            "top_tokens": positive[: min(12, max_words)],
            "method": "Input × Gradient (XLM-RoBERTa Embeddings)",
            "disclaimer": (
                "Highlights reflect local gradient sensitivity inside the truncated 256-token "
                "input window toward the predicted class. They show model influence, not "
                "objective proof of bias or factual falsity."
            ),
        }
    except Exception as exc:
        return {
            "available": False,
            "target_class": target_class,
            "word_attributions": [],
            "top_tokens": [],
            "method": "Input × Gradient",
            "reason": f"Attribution computation unavailable: {exc}",
        }
