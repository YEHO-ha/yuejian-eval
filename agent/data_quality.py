# -*- coding: utf-8 -*-
"""Deterministic data-quality checks used by the planner before execution."""
from __future__ import annotations

import json
import os


def inspect_dataset(path, task=None):
    result = {"path": os.path.abspath(path) if path else None, "task": task,
              "readable": False, "n_rows": 0, "n_invalid": 0, "ids": 0,
              "duplicate_ids": 0, "missing_id": 0, "missing_claim": 0,
              "missing_evidence": 0, "missing_gold": 0, "labels": {},
              "fatal": [], "warnings": []}
    if not path or not os.path.isfile(path):
        result["fatal"].append("dataset_missing")
        return result
    result["readable"] = True
    seen = set()
    try:
        with open(path, encoding="utf-8-sig") as fh:
            for lineno, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                result["n_rows"] += 1
                try:
                    row = json.loads(line)
                except ValueError:
                    result["n_invalid"] += 1
                    continue
                rid = row.get("id")
                if rid is None:
                    result["missing_id"] += 1
                elif str(rid) in seen:
                    result["duplicate_ids"] += 1
                else:
                    seen.add(str(rid))
                    result["ids"] += 1
                if not (row.get("claim") or row.get("question") or row.get("answer")):
                    result["missing_claim"] += 1
                ev = row.get("evidence") or row.get("context")
                if ev is None and not row.get("answer"):
                    result["missing_evidence"] += 1
                gold = row.get("gold") or row.get("label") or row.get("gold_spans")
                if gold is None:
                    result["missing_gold"] += 1
                label = str(gold) if gold is not None else "<missing>"
                result["labels"][label] = result["labels"].get(label, 0) + 1
    except OSError as exc:
        result["fatal"].append("dataset_read_error:%s" % exc)
        return result
    if result["n_rows"] == 0:
        result["fatal"].append("dataset_empty")
    if result["n_invalid"]:
        result["fatal"].append("invalid_json_rows")
    if result["duplicate_ids"]:
        result["fatal"].append("duplicate_ids")
    if result["missing_id"]:
        result["fatal"].append("missing_ids")
    if result["missing_claim"]:
        result["warnings"].append("some_rows_missing_claim")
    if result["missing_gold"]:
        result["warnings"].append("some_rows_missing_gold")
    return result
