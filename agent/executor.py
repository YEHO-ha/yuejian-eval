# -*- coding: utf-8 -*-
"""Controlled execution wrapper for the Evaluation Agent."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from .contracts import AgentError, validate_task_spec, validate_run_record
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


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)


def _run_id(spec):
    blob = json.dumps({k: spec.get(k) for k in ("task", "model_path", "dataset", "labels", "max_length")},
                      sort_keys=True, ensure_ascii=False).encode("utf-8")
    return time.strftime("%Y%m%d-%H%M%S") + "-" + hashlib.sha256(blob).hexdigest()[:8]


def plan_run(spec, run_dir):
    spec = validate_task_spec(spec)
    os.makedirs(run_dir, exist_ok=True)
    commands = build_commands(spec, run_dir)
    record = {
        "run_id": _run_id(spec), "status": "planned", "task": spec["task"],
        "model_id": spec.get("model_id"), "model_path": spec.get("model_path"),
        "dataset": spec.get("dataset"), "command": commands[0]["argv"] if commands else [],
        "commands": commands, "exit_code": None,
        "engine_sha_before": engine_snapshot(), "engine_sha_after": engine_snapshot(),
        "metrics": None, "raw": {}, "spec": spec,
    }
    _write_json(os.path.join(run_dir, "task.json"), spec)
    _write_json(os.path.join(run_dir, "run.json"), record)
    return record


def execute(spec, run_dir, confirm=False, timeout=3600):
    """Execute a validated task. Refuses to run without explicit confirm=True."""
    if not confirm:
        raise AgentError("execution requires confirm=True")
    spec = validate_task_spec(spec)
    os.makedirs(run_dir, exist_ok=True)
    before = engine_snapshot()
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
    # Metrics are read from real command outputs only; never inferred from narration.
    metrics = None
    raw = {}
    if status == "completed":
        if spec["task"] == "relation_eval":
            report = os.path.join(run_dir, "report.json")
            if os.path.isfile(report):
                data = json.load(open(report, encoding="utf-8"))
                raw["report"] = report
                metrics = {k: data.get(k) for k in ("total", "coverage", "scored", "macro_f1",
                                                    "class_counts", "per_class", "status")}
        elif spec["task"] == "span_eval":
            metrics_path = os.path.join(run_dir, "span_metrics.json")
            if os.path.isfile(metrics_path):
                data = json.load(open(metrics_path, encoding="utf-8"))
                raw["metrics"] = metrics_path
                metrics = data.get("metrics")
    record = {
        "run_id": _run_id(spec), "status": status, "task": spec["task"],
        "model_id": spec.get("model_id"), "model_path": spec.get("model_path"),
        "dataset": spec.get("dataset"), "command": commands[0]["argv"] if commands else [],
        "commands": runs, "exit_code": (runs[-1]["exit_code"] if runs else None),
        "started_at": started, "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "engine_sha_before": before, "engine_sha_after": after,
        "metrics": metrics, "raw": raw, "error": error, "spec": spec,
    }
    validate_run_record(record)
    _write_json(os.path.join(run_dir, "run.json"), record)
    return record
