# -*- coding: utf-8 -*-
"""Deterministic acceptance checks for Evaluation Agent run artifacts.

This is an artifact checker, not a model benchmark: it only verifies that a run
really completed under the frozen-engine guard, produced the declared artifact,
and did not silently turn a malformed/all-unknown span file into a perfect score.
"""
from __future__ import annotations

import json
import os

from .contracts import AgentError


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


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
    constraints = run.get("constraints") or (run.get("spec") or {}).get("constraints") or {}
    checks["constraints_true"] = all(constraints.get(k) is True for k in (
        "no_training", "no_data_deletion", "no_external_network",
        "no_engine_modification", "no_auto_publish"))
    metrics = run.get("metrics") or {}
    task = run.get("task")
    if task == "relation_eval":
        checks["metrics_present"] = isinstance(metrics, dict) and metrics.get("total", 0) > 0
    elif task == "span_eval":
        checks["metrics_present"] = isinstance(metrics, dict) and metrics.get("n_rows", 0) > 0
        checks["gold_known"] = metrics.get("gold_unknown", 0) < metrics.get("n_rows", 0)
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
        "note": "Artifact acceptance only. It does not prove model quality, service readiness, or human acceptance.",
    }


def write_acceptance(run_dirs, out_path):
    data = build_acceptance(run_dirs)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return data
