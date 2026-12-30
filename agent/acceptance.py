# -*- coding: utf-8 -*-
"""Deterministic acceptance checks for Evaluation Agent run artifacts.

The checker reads the actual dataset and prediction files.  It verifies:
* frozen-engine SHA equality before/after the run;
* artifact SHA consistency when the executor recorded them;
* sample-ID completeness, duplicates, coverage and the failure denominator;
* recomputed relation metrics from the report item map and reported metrics;
* span row coverage/failure counts and reported metrics.

It is an artifact checker, not a model benchmark and not human acceptance.
"""
from __future__ import annotations

import hashlib
import json
import os
from collections import Counter

from .contracts import AgentError
from .frozen import FROZEN_ENGINE_SHA


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _jsonl(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for lineno, line in enumerate(fh, 1):
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _ids(rows):
    return [str(r.get("id")) for r in rows if r.get("id") is not None]


def _close(a, b, tol=1e-7):
    if a is None or b is None:
        return a is b
    return abs(float(a) - float(b)) <= tol


def _check_artifacts(run_dir, run, checks, reasons):
    raw = run.get("raw") or {}
    for key in ("report_sha256", "metrics_sha256", "predictions_sha256"):
        expected = raw.get(key)
        if not expected:
            continue
        relpath = raw.get("report" if key == "report_sha256" else
                          "metrics" if key == "metrics_sha256" else "predictions")
        path = relpath or os.path.join(run_dir, {"report_sha256": "report.json",
                                                  "metrics_sha256": "span_metrics.json",
                                                  "predictions_sha256": "predictions.jsonl"}[key])
        if not os.path.isfile(path):
            checks[key] = False
            continue
        checks[key] = _sha256(path) == expected
    return raw


def _check_relation(run_dir, run, spec, metrics, checks):
    raw = run.get("raw") or {}
    report_path = raw.get("report") or os.path.join(run_dir, "report.json")
    pred_path = raw.get("predictions") or os.path.join(run_dir, "predictions.jsonl")
    dataset_path = spec.get("dataset")
    checks["report_readable"] = bool(report_path and os.path.isfile(report_path))
    checks["predictions_readable"] = bool(pred_path and os.path.isfile(pred_path))
    checks["dataset_readable"] = bool(dataset_path and os.path.isfile(dataset_path))
    if not all(checks[k] for k in ("report_readable", "predictions_readable", "dataset_readable")):
        return
    report = _load(report_path)
    preds = _jsonl(pred_path)
    dataset = _jsonl(dataset_path)
    data_ids = _ids(dataset)
    pred_ids = _ids(preds)
    items = report.get("items") or {}
    report_ids = [str(k) for k in items]
    checks["sample_ids_complete"] = (len(dataset) == len(preds) == len(items)
                                     and len(set(data_ids)) == len(data_ids)
                                     and set(data_ids) == set(pred_ids) == set(report_ids))
    checks["prediction_ids_unique"] = len(pred_ids) == len(set(pred_ids))
    statuses = Counter(str(p.get("status")) for p in preds)
    completed = statuses.get("completed", 0)
    failed = statuses.get("failed", 0) + statuses.get("unknown", 0)
    coverage = completed / float(len(dataset)) if dataset else 0.0
    checks["coverage_complete"] = _close(coverage, 1.0) and _close(report.get("coverage"), 1.0)
    checks["failure_denominator_reported"] = (int(report.get("total", -1)) == len(dataset)
                                              and int(report.get("scored", -1)) == completed
                                              and int(report.get("total", 0) - report.get("scored", 0)) == failed)
    counts = Counter(str(v.get("reference")) for v in items.values())
    checks["class_counts_match"] = dict(counts) == dict(report.get("class_counts") or {})
    labels = spec.get("labels") or ["supports", "refutes", "insufficient"]
    # The engine always emits three classes; a binary request is an external
    # projection over this full report.  Validate the full report here, then
    # validate the projection separately below.
    report_labels = list((report.get("per_class") or {}).keys()) or labels
    per_class = {}
    for label in report_labels:
        tp = sum(1 for v in items.values() if v.get("reference") == label and v.get("prediction") == label)
        fp = sum(1 for v in items.values() if v.get("reference") != label and v.get("prediction") == label)
        fn = sum(1 for v in items.values() if v.get("reference") == label and v.get("prediction") != label)
        precision = tp / float(tp + fp) if tp + fp else 0.0
        recall = tp / float(tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1}
    reported = report.get("per_class") or {}
    present = [label for label in report_labels if counts.get(label, 0) > 0]
    checks["metrics_recomputed"] = all(
        _close(per_class[label]["precision"], (reported.get(label) or {}).get("precision"), 1e-6)
        and _close(per_class[label]["recall"], (reported.get(label) or {}).get("recall"), 1e-6)
        and _close(per_class[label]["f1"], (reported.get(label) or {}).get("f1"), 1e-6)
        for label in present) if present else False
    if present:
        macro_present = sum(per_class[label]["f1"] for label in present) / len(present)
        checks["present_class_macro_f1"] = _close(
            macro_present, sum((reported.get(label) or {}).get("f1", 0) for label in present) / len(present), 1e-6)
    else:
        checks["present_class_macro_f1"] = False
    if len(labels) == 2:
        projection_path = raw.get("binary_projection") or os.path.join(run_dir, "binary_projection.json")
        checks["binary_projection_present"] = bool(projection_path and os.path.isfile(projection_path))
        if checks["binary_projection_present"]:
            projection = _load(projection_path)
            expected_binary = counts.get("supports", 0) + counts.get("refutes", 0)
            checks["binary_projection_valid"] = (
                projection.get("status") == "ok"
                and int(projection.get("total_binary", -1)) == expected_binary
                and int(projection.get("excluded_insufficient", -1)) == counts.get("insufficient", 0)
                and all(k in (projection.get("per_class") or {}) for k in ("supports", "refutes")))
        else:
            checks["binary_projection_valid"] = False


def _check_span(run_dir, run, spec, metrics, checks):
    raw = run.get("raw") or {}
    metrics_path = raw.get("metrics") or os.path.join(run_dir, "span_metrics.json")
    pred_path = raw.get("predictions") or os.path.join(run_dir, "span_predictions.jsonl")
    dataset_path = spec.get("dataset")
    checks["metrics_readable"] = bool(metrics_path and os.path.isfile(metrics_path))
    checks["predictions_readable"] = bool(pred_path and os.path.isfile(pred_path))
    checks["dataset_readable"] = bool(dataset_path and os.path.isfile(dataset_path))
    if not all(checks[k] for k in ("metrics_readable", "predictions_readable", "dataset_readable")):
        return
    data = _load(metrics_path)
    actual = data.get("metrics") or {}
    preds = _jsonl(pred_path)
    dataset = _jsonl(dataset_path)
    data_ids, pred_ids = _ids(dataset), _ids(preds)
    checks["sample_ids_complete"] = (len(dataset) == len(preds)
                                     and len(set(data_ids)) == len(data_ids)
                                     and set(data_ids) == set(pred_ids))
    checks["prediction_ids_unique"] = len(pred_ids) == len(set(pred_ids))
    statuses = Counter(str(p.get("status")) for p in preds)
    failed = statuses.get("failed", 0) + statuses.get("unknown", 0)
    coverage = (len(dataset) - failed) / float(len(dataset)) if dataset else 0.0
    checks["coverage_complete"] = _close(coverage, 1.0)
    checks["failure_denominator_reported"] = (int(actual.get("n_rows", -1)) == len(dataset)
                                              and int(actual.get("failed", 0)) == statuses.get("failed", 0)
                                              and int(actual.get("unknown", 0)) == statuses.get("unknown", 0))
    checks["metrics_present"] = bool(actual) and actual.get("n_rows", 0) > 0
    checks["gold_known"] = actual.get("gold_unknown", 0) < actual.get("n_rows", 0)
    checks["metrics_coherent"] = all(k in actual for k in ("precision", "recall", "f1",
                                                            "clean_false_alarm_rate", "clean_rows"))


def _check_run(run_dir):
    run_path = os.path.join(run_dir, "run.json")
    checks = {}
    reasons = []
    if not os.path.isfile(run_path):
        return {"run_dir": os.path.abspath(run_dir), "ok": False,
                "checks": {"run_json": False}, "reasons": ["missing run.json"]}
    run = _load(run_path)
    checks["run_json"] = True
    checks["status_completed"] = run.get("status") == "completed"
    checks["exit_zero"] = run.get("exit_code") == 0
    before = run.get("engine_sha_before") or {}
    after = run.get("engine_sha_after") or {}
    checks["engine_sha_present"] = bool(before) and bool(after)
    checks["engine_sha_unchanged"] = bool(before) and before == after
    checks["engine_sha_matches_frozen"] = all(
        before.get(name) == digest for name, digest in FROZEN_ENGINE_SHA.items())
    constraints = run.get("constraints") or (run.get("spec") or {}).get("constraints") or {}
    checks["constraints_true"] = all(constraints.get(k) is True for k in (
        "no_training", "no_data_deletion", "no_external_network",
        "no_engine_modification", "no_auto_publish"))
    raw = _check_artifacts(run_dir, run, checks, reasons)
    metrics = run.get("metrics") or {}
    task = run.get("task")
    spec = run.get("spec") or {}
    if task == "relation_eval":
        _check_relation(run_dir, run, spec, metrics, checks)
    elif task == "span_eval":
        _check_span(run_dir, run, spec, metrics, checks)
    else:
        checks["metrics_present"] = bool(metrics)
    for k, v in checks.items():
        if not v:
            reasons.append(k)
    return {"run_dir": os.path.abspath(run_dir), "ok": all(checks.values()),
            "checks": checks, "reasons": reasons, "run_id": run.get("run_id"),
            "task": task, "model": run.get("model_id") or run.get("model_path"),
            "status": run.get("status"), "exit_code": run.get("exit_code")}


def build_acceptance(run_dirs):
    if not run_dirs:
        raise AgentError("acceptance needs at least one run directory")
    checks = [_check_run(d) for d in run_dirs]
    return {
        "ok": all(c["ok"] for c in checks),
        "n_runs": len(checks),
        "n_passed": sum(1 for c in checks if c["ok"]),
        "n_failed": sum(1 for c in checks if not c["ok"]),
        "runs": checks,
        "note": "Artifact acceptance only. It reads real predictions and checks provenance/coverage; it does not prove model quality, service readiness, or human acceptance.",
    }


def write_acceptance(run_dirs, out_path):
    data = build_acceptance(run_dirs)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return data
