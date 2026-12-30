# -*- coding: utf-8 -*-
"""Controlled execution wrapper for the Evaluation Agent.

Safety properties enforced here (not merely in the natural-language parser):
* frozen-engine SHA must already equal the formal baseline before planning/execution;
* model aliases/paths must be configured, real paths must stay under allowed roots,
  symlinks are resolved and reported, task type/weights/authorization are checked;
* datasets are real files under configured data roots;
* run directories live under a configured, non-overwriting runs root;
* every command is a local argv process, never ``shell=True``.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from .config import load_config
from .contracts import AgentError, validate_task_spec, validate_run_record
from .frozen import FROZEN_ENGINE_SHA
from .model_registry import validate_dataset, validate_model
from .tool_registry import REPO_ROOT, build_commands

ENGINE_FILES = ("yuejian_eval.py", "backends.py", "span_backend.py")


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def engine_snapshot():
    out = {}
    for name in ENGINE_FILES:
        p = REPO_ROOT / name
        out[name] = file_sha256(p) if p.is_file() else None
    return out


def assert_frozen_engine(snapshot=None):
    """Refuse to proceed unless the engine already equals the frozen baseline."""
    actual = snapshot if snapshot is not None else engine_snapshot()
    if actual != FROZEN_ENGINE_SHA:
        bad = [name for name in ENGINE_FILES if actual.get(name) != FROZEN_ENGINE_SHA.get(name)]
        raise AgentError("frozen engine mismatch before execution: %s" % (", ".join(bad) or "snapshot"))
    return actual


def _under(path, root):
    try:
        return os.path.commonpath([os.path.normcase(os.path.realpath(path)),
                                   os.path.normcase(os.path.realpath(root))]) == os.path.normcase(
                                       os.path.realpath(root))
    except ValueError:
        return False


def prepare_run_dir(run_dir, cfg=None):
    """Resolve a run directory under the configured root; never overwrite a non-empty one."""
    cfg = cfg or load_config()
    root = os.path.abspath(cfg["runs_root"])
    os.makedirs(root, exist_ok=True)
    requested = str(run_dir or "").strip()
    if not requested:
        raise AgentError("run directory is required")
    candidate = requested if os.path.isabs(requested) else os.path.join(root, requested)
    candidate = os.path.abspath(candidate)
    if not _under(candidate, root):
        raise AgentError("run directory is outside configured runs_root: %s" % candidate)
    if os.path.normcase(candidate) == os.path.normcase(root):
        raise AgentError("run directory must be an independent child of runs_root: %s" % candidate)
    if os.path.islink(candidate):
        raise AgentError("run directory must not be a symlink: %s" % candidate)
    if os.path.exists(candidate) and os.listdir(candidate):
        raise AgentError("run directory is not empty; refusing to overwrite: %s" % candidate)
    os.makedirs(candidate, exist_ok=True)
    return candidate


def _validate_security(spec, cfg):
    """Validate and normalize model/dataset references for the executor."""
    task = spec["task"]
    if task in ("relation_eval", "span_eval"):
        ref = spec.get("model_id") or spec.get("model_path")
        model = validate_model(ref, expected_task=task, cfg=cfg)
        dataset = validate_dataset(spec.get("dataset"), cfg=cfg)
        spec["model_id"] = model["alias"] or spec.get("model_id")
        spec["model_path"] = model["path"]
        spec["dataset"] = dataset["path"]
        from .compatibility import check_task_compatibility
        compatibility = check_task_compatibility(spec, cfg=cfg)
        return {"model": model, "dataset": dataset, "compatibility": compatibility}
    if task == "compare":
        models = spec.get("models") or []
        if not isinstance(models, list) or len(models) < 2:
            raise AgentError("compare needs at least two models")
        normalized = []
        for item in models:
            if not isinstance(item, dict) or not item.get("name") or not item.get("path"):
                raise AgentError("compare entries need name and path")
            model = validate_model(item["path"], cfg=cfg)
            normalized.append({"name": str(item["name"]), "path": model["path"]})
        spec["models"] = normalized
        security = {"models": normalized}
        if spec.get("dataset"):
            security["dataset"] = validate_dataset(spec.get("dataset"), cfg=cfg)
            spec["dataset"] = security["dataset"]["path"]
            from .compatibility import check_task_compatibility
            security["compatibility"] = check_task_compatibility(spec, cfg=cfg)
        return security
    if task == "data_quality":
        dataset = validate_dataset(spec.get("dataset"), cfg=cfg)
        spec["dataset"] = dataset["path"]
        from .compatibility import check_task_compatibility
        compatibility = check_task_compatibility(spec, cfg=cfg)
        return {"dataset": dataset, "compatibility": compatibility}
    return {}


def preflight(spec, config_path=None):
    """Run all non-executing safety checks and return a normalized spec/security record."""
    cfg = load_config(config_path)
    from .plan_normalizer import normalize_task_spec
    spec = normalize_task_spec(spec, cfg=cfg)
    engine = assert_frozen_engine()
    security = _validate_security(spec, cfg)
    return {"ok": True, "spec": spec, "security": security, "engine_sha": engine}



def _write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)


def _run_id(spec):
    blob = json.dumps({k: spec.get(k) for k in ("task", "model_path", "dataset", "labels", "max_length")},
                      sort_keys=True, ensure_ascii=False).encode("utf-8")
    return time.strftime("%Y%m%d-%H%M%S") + "-" + hashlib.sha256(blob).hexdigest()[:8]


def plan_run(spec, run_dir, config_path=None):
    cfg = load_config(config_path)
    from .plan_normalizer import normalize_task_spec
    spec = normalize_task_spec(spec, cfg=cfg)
    assert_frozen_engine()
    security = _validate_security(spec, cfg)
    run_dir = prepare_run_dir(run_dir, cfg)
    commands = build_commands(spec, run_dir)
    record = {
        "run_id": _run_id(spec), "status": "planned", "task": spec["task"],
        "model_id": spec.get("model_id"), "model_path": spec.get("model_path"),
        "dataset": spec.get("dataset"), "command": commands[0]["argv"] if commands else [],
        "commands": commands, "exit_code": None,
        "engine_sha_before": engine_snapshot(), "engine_sha_after": engine_snapshot(),
        "security": security, "metrics": None, "raw": {}, "spec": spec,
    }
    _write_json(os.path.join(run_dir, "task.json"), spec)
    _write_json(os.path.join(run_dir, "run.json"), record)
    return record


def execute(spec, run_dir, confirm=False, timeout=3600, config_path=None):
    """Execute a validated task. Refuses to run without explicit confirm=True."""
    if not confirm:
        raise AgentError("execution requires confirm=True")
    cfg = load_config(config_path)
    from .plan_normalizer import normalize_task_spec
    spec = normalize_task_spec(spec, cfg=cfg)
    before = assert_frozen_engine()
    security = _validate_security(spec, cfg)
    run_dir = prepare_run_dir(run_dir, cfg)
    commands = build_commands(spec, run_dir)
    _write_json(os.path.join(run_dir, "task.json"), spec)
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    runs = []
    status = "completed"
    error = None
    for i, item in enumerate(commands):
        stdout_path = os.path.join(run_dir, "c%02d.stdout.log" % (i + 1))
        stderr_path = os.path.join(run_dir, "c%02d.stderr.log" % (i + 1))
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        try:
            proc = subprocess.run(item["argv"], cwd=str(REPO_ROOT), env=env,
                                  capture_output=True, text=True, timeout=timeout)
            out, err, rc = proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as exc:
            out, err, rc = (exc.stdout or ""), (exc.stderr or "") + "\nTIMEOUT", 124
        with open(stdout_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(out or "")
        with open(stderr_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(err or "")
        runs.append({"name": item["name"], "argv": item["argv"], "exit_code": rc,
                     "stdout": stdout_path, "stderr": stderr_path,
                     "outputs": item.get("outputs", {})})
        if rc != 0:
            status = "failed"
            error = "%s exited %d" % (item["name"], rc)
            break
    after = engine_snapshot()
    if before != after:
        status = "failed"
        error = (error + "; " if error else "") + "frozen engine changed during run"
    metrics = None
    raw = {}
    if status == "completed":
        if spec["task"] == "relation_eval":
            report = os.path.join(run_dir, "report.json")
            preds = os.path.join(run_dir, "predictions.jsonl")
            if os.path.isfile(report):
                data = json.load(open(report, encoding="utf-8"))
                raw["report"] = report
                raw["predictions"] = preds
                raw["report_sha256"] = file_sha256(report)
                if os.path.isfile(preds):
                    raw["predictions_sha256"] = file_sha256(preds)
                metrics = {k: data.get(k) for k in ("total", "coverage", "scored", "macro_f1",
                                                     "class_counts", "per_class", "status")}
                if len(spec.get("labels") or []) == 2:
                    from .binary_projection import project
                    projection_path = os.path.join(run_dir, "binary_projection.json")
                    projection = project(
                        spec["dataset"], preds,
                        order=(spec.get("label_projection") or {}).get("engine_labels"),
                        output_path=projection_path)
                    raw["binary_projection"] = projection_path
                    raw["binary_projection_sha256"] = file_sha256(projection_path) if os.path.isfile(projection_path) else None
                    metrics["binary_projection"] = projection
        elif spec["task"] == "span_eval":
            metrics_path = os.path.join(run_dir, "span_metrics.json")
            preds = os.path.join(run_dir, "span_predictions.jsonl")
            if os.path.isfile(metrics_path):
                data = json.load(open(metrics_path, encoding="utf-8"))
                raw["metrics"] = metrics_path
                raw["predictions"] = preds
                raw["metrics_sha256"] = file_sha256(metrics_path)
                if os.path.isfile(preds):
                    raw["predictions_sha256"] = file_sha256(preds)
                metrics = data.get("metrics")
        elif spec["task"] == "data_quality":
            quality_path = os.path.join(run_dir, "data_quality.json")
            if os.path.isfile(quality_path):
                data = json.load(open(quality_path, encoding="utf-8"))
                raw["data_quality"] = quality_path
                raw["data_quality_sha256"] = file_sha256(quality_path)
                metrics = data
        elif spec["task"] == "compare":
            compare_path = os.path.join(run_dir, "compare.json")
            if os.path.isfile(compare_path):
                data = json.load(open(compare_path, encoding="utf-8"))
                raw["compare"] = compare_path
                raw["compare_sha256"] = file_sha256(compare_path)
                metrics = {"status": data.get("status"),
                           "models": data.get("models"),
                           "results": data.get("results")}
    record = {
        "run_id": _run_id(spec), "status": status, "task": spec["task"],
        "model_id": spec.get("model_id"), "model_path": spec.get("model_path"),
        "dataset": spec.get("dataset"), "command": commands[0]["argv"] if commands else [],
        "commands": runs, "exit_code": (runs[-1]["exit_code"] if runs else None),
        "started_at": started, "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "engine_sha_before": before, "engine_sha_after": after,
        "security": security, "metrics": metrics, "raw": raw, "error": error, "spec": spec,
    }
    validate_run_record(record)
    _write_json(os.path.join(run_dir, "run.json"), record)
    return record
