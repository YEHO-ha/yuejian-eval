# -*- coding: utf-8 -*-
"""Authorized local HF adapter used only for P10 external evaluation.

Modes:
  nli        -> (premise, hypothesis) -> entailment/neutral/contradiction
  zero_shot  -> text -> one of task.adapter.params.candidate_labels

No network, no training, no output writes.  The caller supplies a local model
directory and row fields; the adapter records no hidden state.
"""
from __future__ import annotations

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


def _label_index(model, needle):
    needle = needle.lower()
    for idx, label in model.config.id2label.items():
        if needle in str(label).lower():
            return int(idx)
    raise RuntimeError("label %r not found in model config: %r" % (needle, model.config.id2label))


def _run_batch(model, tokenizer, batch, device, max_length):
    enc = tokenizer(batch, padding=True, truncation=True, max_length=max_length, return_tensors="pt")
    enc = {k: v.to(device) for k, v in enc.items()}
    with torch.no_grad():
        logits = model(**enc).logits
    return logits.cpu()


def predict(rows, task):
    params = (task.get("adapter") or {}).get("params") or {}
    mode = params.get("mode", "nli")
    model_path = (task.get("model") or {}).get("path")
    if not model_path:
        raise ValueError("task.model.path is required for hf_adapter")
    device = params.get("device") or ("cuda" if torch.cuda.is_available() else "cpu")
    max_length = int((task.get("inference") or {}).get("max_length") or 256)
    batch_size = int((task.get("inference") or {}).get("batch_size") or 8)
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(model_path, local_files_only=True)
    model.to(device).eval()

    if mode == "nli":
        pairs = [(str(r.get("premise") or ""), str(r.get("hypothesis") or "")) for r in rows]
        outputs = []
        labels = [str(model.config.id2label[i]) for i in sorted(model.config.id2label)]
        for start in range(0, len(pairs), batch_size):
            batch = pairs[start:start + batch_size]
            logits = _run_batch(model, tokenizer, batch, device, max_length)
            ids = logits.argmax(dim=-1).tolist()
            probs = logits.softmax(dim=-1)
            for offset, (row, idx) in enumerate(zip(rows[start:start + batch_size], ids)):
                outputs.append({"id": row.get("id"), "prediction": labels[idx],
                                "scores": {labels[i]: float(probs[offset][i]) for i in range(len(labels))}})
        return outputs

    if mode == "zero_shot":
        candidates = list(params.get("candidate_labels") or [])
        if not candidates:
            raise ValueError("candidate_labels required for zero_shot")
        # NLI-style verbalization: premise=text, hypothesis=template(label)
        template = params.get("hypothesis_template") or "This text is {}."
        outputs = []
        all_pairs = []
        for row in rows:
            text = str(row.get((task.get("fields") or {}).get("text") or "text") or "")
            for label in candidates:
                all_pairs.append((text, template.format(label)))
        for start in range(0, len(all_pairs), batch_size):
            logits = _run_batch(model, tokenizer, all_pairs[start:start + batch_size], device, max_length)
            # store per-pair entailment score
            for offset in range(logits.shape[0]):
                text_idx = (start + offset) // len(candidates)
                label_idx = (start + offset) % len(candidates)
                if text_idx >= len(rows):
                    continue
                if label_idx == 0:
                    outputs.append({"id": rows[text_idx].get("id"), "scores": {}})
                outputs[text_idx]["scores"][candidates[label_idx]] = float(
                    torch.softmax(logits[offset], dim=-1)[_label_index(model, "entailment")])
        # choose highest entailment score
        for out in outputs:
            out["prediction"] = max(out["scores"], key=out["scores"].get)
        return outputs

    raise ValueError("unsupported hf_adapter mode: %s" % mode)
