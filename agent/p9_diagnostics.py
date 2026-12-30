# -*- coding: utf-8 -*-
"""P9-06 traceable diagnostics over real RAGTruth/ToxicSpans outputs.

Every finding carries the sample ids it was derived from.  The report explicitly
labels these as associations over the observed rows, not causal explanations.
"""
from __future__ import annotations

import json
import os

from .plugins import default_registry
from .research_diagnose import (classification_metrics, error_by_category,
                                false_alarm_miss_audit, span_boundary_audit,
                                evidence_sufficiency_audit, cross_language_delta,
                                error_clusters)


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def diagnose_ragtruth(root):
    base = os.path.join(root, "examples", "ragtruth_generic")
    dataset = _load(os.path.join(base, "ragtruth_generic_dev.jsonl"))
    cls_pred_path = os.path.join(base, "runs", "ragtruth_cls_model", "predictions.jsonl")
    span_pred_path = os.path.join(base, "runs", "ragtruth_span_model", "predictions.jsonl")
    if not os.path.isfile(cls_pred_path):
        return {"status": "BLOCKED", "reason": "RAGTruth classification predictions missing"}
    cls_pred = {r["id"]: r for r in _load(cls_pred_path)}
    cls_rows = []
    for row in dataset:
        pred = cls_pred.get(row.get("id"), {})
        gold = row.get("gold")
        # The packaged RAGTruth fixture stores integer gold (1=hallucinated,
        # 0=faithful), while the external prediction file stores label names.
        # Normalize here; do not compare an int to a string and report 0%.
        if isinstance(gold, (int, float)) and not isinstance(gold, bool):
            gold = "hallucinated" if int(gold) == 1 else "faithful"
        cls_rows.append({"id": row.get("id"), "gold": gold,
                         "prediction": pred.get("prediction"), "lang": "en",
                         "evidence": row.get("context", ""), "claim": row.get("text", "")})
    findings = {
        "classification": classification_metrics(cls_rows),
        "false_alarm_miss": false_alarm_miss_audit(
            cls_rows, normal_label="faithful", positive_label="hallucinated"),
        "error_category": error_by_category(cls_rows, category_key="lang"),
        "error_clusters": error_clusters(cls_rows, max_clusters=8, min_size=2),
        "cross_language": cross_language_delta(cls_rows),
        "contamination": {"status": "NOT_APPLICABLE",
                          "reason": "RAGTruth local fixture is evaluation-only; no train split is present to audit"},
        "paired_comparison": {"status": "BLOCKED",
                              "reason": "only one external model prediction set is present; a paired comparison needs a second model's predictions on the same ids"},
        "evidence_sufficiency": evidence_sufficiency_audit(cls_rows),
        "trace": {
            "dataset": os.path.join(base, "ragtruth_generic_dev.jsonl"),
            "n_rows": len(cls_rows),
            "prediction_file": cls_pred_path,
            "example_ids": [r["id"] for r in cls_rows if r.get("gold") != r.get("prediction")][:20],
        },
    }
    if os.path.isfile(span_pred_path):
        span_pred = {r["id"]: r for r in _load(span_pred_path)}
        span_rows = []
        for row in dataset:
            p = span_pred.get(row.get("id"), {})
            span_rows.append({"id": row.get("id"), "gold_spans": row.get("gold_spans") or [],
                              "pred_spans": p.get("pred_spans") or p.get("spans") or []})
        findings["span_boundary"] = span_boundary_audit(span_rows)
        findings["span_trace_ids"] = [r["id"] for r in span_rows if r.get("gold_spans") != r.get("pred_spans")][:20]
    # Image/pointcloud diagnostics are exercised through their plugins.
    findings["image_plugin"] = {
        "status": "contract_tested",
        "reason": "no real CIFAR-10/MVTec file present; metric/diagnostic plugins are available but dataset is BLOCKED",
    }
    findings["pointcloud_plugin"] = {
        "status": "contract_tested",
        "reason": "no real 3DMatch file present; registration metric plugin is available but dataset is BLOCKED",
    }
    findings["conclusion_type"] = "association_over_observed_rows_not_causal"
    return {"status": "PASS", "findings": findings}


def diagnose_toxic(root):
    path = os.environ.get("P9_TOXICSPANS") or (
        "C:/Users/YEHO/Documents/ChatGPT/粤鉴AI/YueJian-DualBench-V6_P0_20261204/"
        "04_external/safety_reference/reference_toxicspans.jsonl")
    if not os.path.isfile(path):
        return {"status": "BLOCKED", "reason": "ToxicSpans file missing"}
    # Reuse the transparent baseline from p9_external without duplicating metrics.
    from .p9_external import _toxicspans
    out = _toxicspans()
    if out.get("status") != "PASS":
        return out
    return {"status": "PASS", "dataset": out["dataset"], "metrics": out["metrics"],
            "conclusion_type": "association_over_observed_rows_not_causal",
            "note": "No causal claim: the baseline is a fixed lexicon and cannot establish cause."}


def run_all(root):
    result = {
        "schema": "yuejian.p9_diagnostics.v1",
        "ragtruth": diagnose_ragtruth(root),
        "toxicspans": diagnose_toxic(root),
        "plugin_manifest": default_registry().validate(),
        "policy": "Findings are associations over real samples; causal explanations require an intervention, not this audit.",
    }
    out_dir = os.path.join(root, "docs", "P9_AGENT_0.6.0_20261230")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "P9_06_RESEARCH_DIAGNOSTICS.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path, result


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print(run_all(root)[0])
