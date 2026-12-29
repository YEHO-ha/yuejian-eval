# -*- coding: utf-8 -*-
"""Append-only experiment memory for the Evaluation Agent.

The run directory remains the source of truth.  This module builds a small,
human-readable index from real ``pipeline_state.json``/``run.json`` artifacts,
so a researcher can compare experiments without re-running anything.

No synthetic metrics, no model calls, no writes outside the configured runs
root (unless an explicit memory path is supplied).
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import time
from collections import defaultdict

from .contracts import AgentError

SCHEMA = "yuejian-agent-experiment/v1"
MEMORY_DIRNAME = "_memory"
MEMORY_FILENAME = "experiments.jsonl"


def _load_json(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def memory_path(runs_root=None, explicit=None):
    if explicit:
        return os.path.abspath(os.path.expanduser(str(explicit)))
    if not runs_root:
        raise AgentError("memory path needs runs_root or explicit path")
    return os.path.join(os.path.abspath(runs_root), MEMORY_DIRNAME, MEMORY_FILENAME)


def _metric_subset(metrics):
    if not isinstance(metrics, dict):
        return {}
    keys = ("macro_f1", "f1", "precision", "recall", "accuracy", "coverage",
            "clean_false_alarm_rate", "n_rows", "char_f1", "span_f1")
    out = {k: metrics[k] for k in keys if metrics.get(k) is not None}
    per = metrics.get("per_class")
    if isinstance(per, dict):
        out["per_class"] = {
            str(k): {m: v.get(m) for m in ("precision", "recall", "f1")
                     if isinstance(v, dict) and v.get(m) is not None}
            for k, v in sorted(per.items()) if isinstance(v, dict)
        }
    return out


def _diagnosis_subset(diag):
    if not isinstance(diag, dict):
        return {}
    out = {}
    for key in ("n_errors", "supports_errors", "n_scored", "n_unscored_or_failed",
                "dominant_error", "error_rate", "false_alarm_rate", "miss_rate"):
        if diag.get(key) is not None:
            out[key] = diag[key]
    return out


def _status_of_step(step):
    return step.get("status")


def build_record(state, run_dir=None):
    """Build a JSON-serializable memory record from one pipeline state."""
    if not isinstance(state, dict):
        raise AgentError("experiment memory needs a pipeline state object")
    spec = state.get("spec") or {}
    artifacts = state.get("artifacts") or {}
    eval_json = artifacts.get("eval_run_json")
    eval_record = _load_json(eval_json) if eval_json else None
    metrics = _metric_subset((eval_record or {}).get("metrics"))
    diag = _diagnosis_subset(_load_json(artifacts.get("diagnosis"))) if artifacts.get("diagnosis") else {}
    failed_steps = []
    for step in state.get("steps") or []:
        if step.get("status") in ("failed", "cancelled") or step.get("failure"):
            failed_steps.append({
                "name": step.get("name"),
                "status": step.get("status"),
                "error": step.get("error"),
                "failure": step.get("failure"),
            })
    started = state.get("started_at")
    finished = state.get("finished_at")
    duration = None
    if started and finished:
        try:
            duration = round((time.mktime(time.strptime(finished, "%Y-%m-%dT%H:%M:%S"))
                              - time.mktime(time.strptime(started, "%Y-%m-%dT%H:%M:%S"))), 3)
        except (TypeError, ValueError):
            duration = None
    pipeline_id = state.get("pipeline_id")
    run_id = (eval_record or {}).get("run_id") or pipeline_id
    return {
        "schema": SCHEMA,
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "started_at": started,
        "finished_at": finished,
        "pipeline_id": pipeline_id,
        "run_id": run_id,
        "run_dir": os.path.abspath(run_dir or state.get("run_dir") or ""),
        "status": state.get("status"),
        "task": spec.get("task"),
        "model_id": spec.get("model_id"),
        "model_path": spec.get("model_path"),
        "dataset": spec.get("dataset"),
        "labels": spec.get("labels"),
        "max_length": spec.get("max_length"),
        "planner": spec.get("planner"),
        "duration_s": duration,
        "metrics": metrics,
        "diagnosis": diag,
        "failed_steps": failed_steps,
        "next": state.get("next"),
        "acceptance_ok": (state.get("artifacts") or {}).get("acceptance_ok"),
        "engine_sha": (state.get("preflight") or {}).get("engine_sha"),
        "artifacts": {k: artifacts.get(k) for k in
                      ("eval_dir", "eval_run_json", "diagnosis", "report", "acceptance")
                      if artifacts.get(k)},
    }


def append_record(record, path):
    """Append one record; identical pipeline+status records are idempotent."""
    if not isinstance(record, dict) or not record.get("schema"):
        raise AgentError("invalid experiment record")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    existing = load_records(path)
    key = (record.get("pipeline_id"), record.get("status"), record.get("finished_at"))
    if any((r.get("pipeline_id"), r.get("status"), r.get("finished_at")) == key
           for r in existing if key[0]):
        return False
    line = json.dumps(record, ensure_ascii=False, sort_keys=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(line + "\n")
    return True


def load_records(path):
    if not path or not os.path.isfile(path):
        return []
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if isinstance(item, dict) and item.get("schema") == SCHEMA:
                out.append(item)
    return out


def record_experiment(state, run_dir=None, config=None, memory_file=None):
    """Record a pipeline state into the configured runs-root memory."""
    cfg = config or {}
    path = memory_path(cfg.get("runs_root"), explicit=memory_file)
    rec = build_record(state, run_dir=run_dir)
    append_record(rec, path)
    return {"path": path, "record": rec}


def query_records(records, task=None, model=None, dataset=None, status=None,
                  since=None, limit=None):
    out = []
    for r in records:
        if task and str(r.get("task")) != str(task):
            continue
        if model and str(r.get("model_id")) != str(model):
            continue
        if dataset and str(r.get("dataset")) != str(dataset):
            continue
        if status and str(r.get("status")) != str(status):
            continue
        if since and str(r.get("recorded_at") or "") < str(since):
            continue
        out.append(r)
    if limit is not None:
        out = out[-int(limit):]
    return out


def _mean(values):
    vals = [v for v in values if isinstance(v, (int, float))]
    return round(sum(vals) / len(vals), 6) if vals else None


def summarize_records(records, group_by="model_id"):
    """Deterministic aggregation; only means over actually-present numbers."""
    groups = defaultdict(list)
    for r in records:
        key = str(r.get(group_by) or "—")
        groups[key].append(r)
    out = {}
    for key, rs in sorted(groups.items()):
        out[key] = {
            "n": len(rs),
            "completed": sum(1 for r in rs if r.get("status") == "completed"),
            "failed": sum(1 for r in rs if r.get("status") == "failed"),
            "cancelled": sum(1 for r in rs if r.get("status") == "cancelled"),
            "metrics": {},
            "last_recorded_at": max((r.get("recorded_at") or "" for r in rs), default=None),
        }
        for metric in ("macro_f1", "f1", "accuracy", "clean_false_alarm_rate"):
            vals = [r.get("metrics", {}).get(metric) for r in rs]
            mean = _mean(vals)
            if mean is not None:
                out[key]["metrics"][metric] = {
                    "n_with_metric": sum(1 for v in vals if isinstance(v, (int, float))),
                    "mean": mean,
                }
    return out


def to_markdown(records):
    lines = ["# Evaluation Agent Experiment Memory", "",
             "| recorded | run | task | model | dataset | status | key metric |",
             "|---|---|---|---|---|---|---|"]
    for r in records:
        m = r.get("metrics") or {}
        key = m.get("macro_f1", m.get("f1", m.get("accuracy")))
        lines.append("| %s | `%s` | %s | %s | %s | %s | %s |" % (
            r.get("recorded_at", ""), r.get("run_id", ""), r.get("task", ""),
            r.get("model_id") or r.get("model_path") or "", r.get("dataset", ""),
            r.get("status", ""), key if key is not None else "—"))
    return "\n".join(lines) + "\n"


def write_dashboard(records, out_path, title="Evaluation Agent Experiment Memory"):
    rows = []
    for r in sorted(records, key=lambda x: x.get("recorded_at") or "", reverse=True):
        m = r.get("metrics") or {}
        key = m.get("macro_f1", m.get("f1", m.get("accuracy")))
        rows.append(
            "<tr><td>%s</td><td><code>%s</code></td><td>%s</td><td>%s</td>"
            "<td>%s</td><td class=\"%s\">%s</td><td>%s</td><td>%s</td></tr>" % (
                html.escape(str(r.get("recorded_at", ""))),
                html.escape(str(r.get("run_id", ""))),
                html.escape(str(r.get("task", ""))),
                html.escape(str(r.get("model_id") or r.get("model_path") or "")),
                html.escape(str(r.get("dataset", ""))),
                "ok" if r.get("status") == "completed" else "bad",
                html.escape(str(r.get("status", ""))),
                html.escape(str(key if key is not None else "—")),
                html.escape(str((r.get("diagnosis") or {}).get("n_errors", "—")))))
    doc = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>%s</title><style>
body{font-family:-apple-system,Segoe UI,Microsoft YaHei,sans-serif;margin:24px;background:#f6f8fa;color:#18212b}
table{border-collapse:collapse;width:100%%;background:#fff}th,td{border:1px solid #dde4ea;padding:8px;font-size:13px;text-align:left}
th{background:#eef3f7}.ok{color:#087a45;font-weight:600}.bad{color:#b42318;font-weight:600}code{word-break:break-all}
</style></head><body><h1>%s</h1><p>Append-only records from real run artifacts; no synthetic metrics.</p>
<table><thead><tr><th>recorded</th><th>run</th><th>task</th><th>model</th><th>dataset</th><th>status</th><th>key metric</th><th>errors</th></tr></thead>
<tbody>%s</tbody></table></body></html>""" % (
        html.escape(title), html.escape(title), "\n".join(rows))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(doc)
    return out_path


def fingerprint(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
