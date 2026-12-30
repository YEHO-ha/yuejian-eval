# -*- coding: utf-8 -*-
"""External binary projection for a frozen three-label relation run.

The frozen engine requires three positional labels.  A user may still ask for a
two-label evaluation (supports vs refutes).  Rather than modifying the frozen
engine or silently dropping ``insufficient`` gold rows, we run the full engine,
keep its three-class report, and compute a clearly-labelled binary projection
over the rows whose gold is supports/refutes.

The projection is deliberately conservative:
* only completed rows with both a gold relation and a probability vector are used;
* ``insufficient`` gold rows are excluded and counted;
* if the three-class scores are unavailable, the result is BLOCKED, not guessed;
* if the model does not contain both supports and refutes, the result is BLOCKED.
"""
from __future__ import annotations

import json
import os

from labels import decode

SUPPORTED = ("supports", "refutes")
FULL_ORDER = ("supports", "refutes", "insufficient")


def _load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for lineno, line in enumerate(fh, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError as exc:
                    raise ValueError("predictions row %d is not JSON: %s" % (lineno, exc))
    return rows


def _gold(row):
    if row.get("gold") is not None:
        return str(row["gold"])
    if row.get("label") is not None:
        return str(row["label"])
    ref = row.get("reference")
    if isinstance(ref, dict):
        return str(ref.get("relation")) if ref.get("relation") is not None else None
    return str(ref) if ref is not None else None


def _per_class(pairs):
    out = {}
    for label in SUPPORTED:
        tp = sum(1 for g, p in pairs if g == label and p == label)
        fp = sum(1 for g, p in pairs if g != label and p == label)
        fn = sum(1 for g, p in pairs if g == label and p != label)
        precision = tp / float(tp + fp) if tp + fp else 0.0
        recall = tp / float(tp + fn) if tp + fn else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if precision + recall else 0.0
        out[label] = {"precision": round(precision, 6), "recall": round(recall, 6),
                      "f1": round(f1, 6), "support": sum(1 for g, _ in pairs if g == label)}
    return out


def project(dataset_path, predictions_path, order=None, output_path=None):
    """Compute and optionally persist the binary projection.

    ``predictions_path`` is the file produced by ``--save-predictions`` and must
    contain ``scores`` for completed rows.  Dataset rows are matched by id.
    """
    if not dataset_path or not os.path.isfile(dataset_path):
        return {"status": "blocked", "reason": "dataset not readable", "dataset": dataset_path}
    if not predictions_path or not os.path.isfile(predictions_path):
        return {"status": "blocked", "reason": "predictions not readable", "predictions": predictions_path}
    rows = _load_jsonl(predictions_path)
    gold_rows = _load_jsonl(dataset_path)
    gold_by_id = {str(r.get("id")): _gold(r) for r in gold_rows if r.get("id") is not None}
    order = list(order or FULL_ORDER)
    if "supports" not in order or "refutes" not in order:
        return {"status": "blocked", "reason": "binary projection needs supports and refutes in engine order"}
    pairs = []
    excluded = 0
    missing_scores = 0
    for row in rows:
        sid = str(row.get("id"))
        g = gold_by_id.get(sid, _gold(row))
        if g == "insufficient":
            excluded += 1
            continue
        if g not in SUPPORTED:
            continue
        if row.get("status") != "completed":
            continue
        scores = row.get("scores")
        if not isinstance(scores, list) or len(scores) != len(order):
            missing_scores += 1
            continue
        try:
            p = decode(order, scores, mode="binary")
        except ValueError:
            missing_scores += 1
            continue
        pairs.append((g, p))
    if not pairs:
        return {"status": "blocked", "reason": "no scored supports/refutes gold rows",
                "excluded_insufficient": excluded, "missing_scores": missing_scores}
    per = _per_class(pairs)
    correct = sum(1 for g, p in pairs if g == p)
    result = {
        "status": "ok",
        "kind": "binary_projection",
        "engine_labels": order,
        "allowed_labels": list(SUPPORTED),
        "excluded_gold": ["insufficient"],
        "excluded_insufficient": excluded,
        "missing_scores": missing_scores,
        "total_binary": len(pairs),
        "accuracy": round(correct / float(len(pairs)), 6),
        "macro_f1": round(sum(v["f1"] for v in per.values()) / len(per), 6),
        "per_class": per,
        "confusion": {g: {p: sum(1 for x, y in pairs if x == g and y == p) for p in SUPPORTED}
                      for g in SUPPORTED},
        "note": "Binary projection is computed externally over supports/refutes gold rows; "
                "the frozen three-class report remains the primary engine output.",
    }
    if output_path:
        with open(output_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        result["path"] = output_path
    return result
