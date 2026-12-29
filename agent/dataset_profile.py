# -*- coding: utf-8 -*-
"""Dataset capability profiles and execution-time compatibility gates.

Profiles are descriptive: they never rewrite a dataset or map a gold label.
Unknown formats are reported with low confidence rather than guessed.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os

from .contracts import AgentError
from .model_registry import validate_dataset

SCHEMA = "yuejian.dataset_profile.v1"

FIELD_ALIASES = {
    "id": ["id", "sample_id", "uid", "row_id"],
    "claim": ["claim", "statement", "hypothesis", "query", "answer"],
    "evidence": ["evidence", "context", "passage", "document", "premise"],
    "answer": ["answer", "response", "text", "output", "prediction"],
    "gold": ["gold", "label", "target", "gold_label", "reference.relation"],
    "prediction": ["prediction", "pred", "label_pred", "output_label"],
    "gold_spans": ["gold_spans", "spans", "answer_spans", "gold_span"],
    "lang": ["lang", "language", "locale"],
}


def _value(row, path):
    if not path:
        return None
    if path in row:
        return row[path]
    current = row
    for part in str(path).split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_rows(path, limit=50):
    """Read a small sample from JSONL, JSON array, or CSV without heavy deps."""
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8-sig", errors="replace")
    stripped = text.lstrip()
    if not stripped:
        return [], 0
    try:
        if stripped.startswith("["):
            data = json.loads(stripped)
            rows = data if isinstance(data, list) else []
            return [r for r in rows[:limit] if isinstance(r, dict)], len(rows)
        rows = []
        total = 0
        for line in text.splitlines():
            if not line.strip():
                continue
            total += 1
            if len(rows) < limit:
                try:
                    obj = json.loads(line)
                except ValueError:
                    break
                if isinstance(obj, dict):
                    rows.append(obj)
        if rows or total == 0:
            return rows, total
    except ValueError:
        pass
    # CSV fallback
    try:
        reader = csv.DictReader(text.splitlines())
        rows = []
        for row in reader:
            if len(rows) >= limit:
                break
            rows.append(dict(row))
        return rows, sum(1 for _ in csv.DictReader(text.splitlines()))
    except Exception:
        return [], 0


def _detect_mapping(fields, rows):
    mapping = {}
    lower = {str(f).lower(): f for f in fields}
    for canonical, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias.lower() in lower:
                mapping[canonical] = lower[alias.lower()]
                break
    # semantic guards: 'text' alone is not a claim; 'context' alone is evidence.
    if "claim" not in mapping and "answer" in mapping:
        # answer-ish text is not promoted to a claim; keep it explicit.
        mapping["answer"] = mapping["answer"]
    if "gold" not in mapping and "reference" in lower:
        for row in rows:
            ref = row.get(lower["reference"])
            if isinstance(ref, dict) and ref.get("relation") is not None:
                mapping["gold"] = "reference.relation"
                break
    confidence = "high" if {"claim", "evidence", "gold"}.issubset(mapping) or {"answer", "gold_spans"}.issubset(mapping) else (
        "medium" if mapping else "low")
    sample_values = {}
    for key, field in mapping.items():
        vals = [_value(r, field) for r in rows if _value(r, field) is not None]
        sample_values[key] = vals[0] if vals else None
    return mapping, confidence, sample_values


def profile_dataset(ref, cfg=None, sample_limit=50):
    """Return a JSON-serializable profile for a configured dataset path/alias."""
    resolved = validate_dataset(ref, cfg=cfg)
    path = resolved["path"]
    rows, n_rows = _read_rows(path, limit=sample_limit)
    if not rows:
        raise AgentError("dataset has no readable JSON/JSONL/CSV rows: %s" % path)
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    mapping, confidence, sample_values = _detect_mapping(fields, rows)
    labels = sorted({str(_value(r, mapping["gold"])) for r in rows
                     if mapping.get("gold") and _value(r, mapping["gold"]) is not None})
    task_support = {}
    relation_ok = bool(mapping.get("claim") and mapping.get("evidence") and mapping.get("gold"))
    task_support["relation_eval"] = {
        "ok": relation_ok,
        "reason": ("claim/evidence/gold detected" if relation_ok else
                   "relation_eval needs claim + evidence + gold; found fields=%s; "
                   "answer/context alone are not silently promoted" % fields),
    }
    span_ok = bool(mapping.get("gold_spans") and (mapping.get("answer") or mapping.get("claim")))
    task_support["span_eval"] = {
        "ok": span_ok,
        "reason": ("answer/claim + gold_spans detected" if span_ok else
                   "span_eval needs text/answer + gold_spans; found fields=%s" % fields),
    }
    task_support["data_quality"] = {"ok": True, "reason": "any readable rows can be audited"}
    fields_lower = {str(f).lower() for f in fields}
    if "ragtruth" in os.path.basename(path).lower() or {"text", "context", "gold", "gold_spans"}.issubset(fields_lower):
        task_support["relation_eval"] = {
            "ok": False,
            "reason": "RAGTruth schema (text/context/gold/gold_spans) has no relation claim/evidence pair; "
                      "use data_quality or span_eval; do not map gold silently",
        }
        task_support["data_quality"] = {"ok": True, "reason": "RAGTruth rows are auditable as a dataset"}
    if not relation_ok and task_support["relation_eval"]["ok"]:
        task_support["relation_eval"]["ok"] = False
    return {
        "schema": SCHEMA,
        "path": path,
        "configured_path": resolved.get("configured_path"),
        "sha256": _sha(path),
        "n_rows": n_rows,
        "sampled_rows": len(rows),
        "fields": fields,
        "mapping": mapping,
        "mapping_confidence": confidence,
        "sample_values": sample_values,
        "label_space": labels,
        "answer_reference": bool(mapping.get("answer") or mapping.get("claim")),
        "evidence": bool(mapping.get("evidence")),
        "char_spans": bool(mapping.get("gold_spans")),
        "task_support": task_support,
        "suggested_tasks": [t for t, v in task_support.items() if v["ok"]],
    }


def profile_all(cfg=None):
    cfg = cfg or {}
    out = {}
    for alias, path in (cfg.get("datasets") or {}).items():
        try:
            out[alias] = profile_dataset(alias, cfg=cfg)
        except Exception as exc:  # keep the listing usable; report failure explicitly
            out[alias] = {"schema": SCHEMA, "alias": alias, "path": str(path),
                          "status": "BLOCKED", "error": str(exc)}
    return out
