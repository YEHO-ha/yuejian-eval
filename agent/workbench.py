# -*- coding: utf-8 -*-
"""Minimal read-only workbench summary over multiple Agent run directories."""
from __future__ import annotations

import json
import os

from .contracts import AgentError


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _key_metric(metrics):
    if not isinstance(metrics, dict):
        return None
    if metrics.get("macro_f1") is not None:
        return metrics.get("macro_f1")
    if metrics.get("f1") is not None:
        return metrics.get("f1")
    per = metrics.get("per_class")
    if isinstance(per, dict):
        vals = [v.get("f1") for v in per.values()
                if isinstance(v, dict) and v.get("f1") is not None and v.get("recall") is not None]
        if vals:
            return round(sum(vals) / len(vals), 6)
    return None


def summarize_run(run_dir):
    p = os.path.join(run_dir, "run.json")
    if not os.path.isfile(p):
        raise AgentError("missing run.json: %s" % p)
    d = _load(p)
    return {
        "run_dir": os.path.abspath(run_dir),
        "run_id": d.get("run_id"),
        "task": d.get("task"),
        "status": d.get("status"),
        "model": d.get("model_id") or d.get("model_path"),
        "dataset": d.get("dataset"),
        "exit_code": d.get("exit_code"),
        "metrics": d.get("metrics"),
        "error": d.get("error"),
        "raw": d.get("raw"),
    }


def build_workbench(run_dirs):
    return {"runs": [summarize_run(d) for d in run_dirs]}


def to_markdown(workbench):
    lines = ["# Evaluation Agent Workbench", "",
             "| run | task | model | status | exit | key metric |",
             "|---|---|---|---|---|---|"]
    for r in workbench["runs"]:
        m = r.get("metrics") or {}
        key = _key_metric(m)
        lines.append("| `%s` | %s | %s | %s | %s | %s |" % (
            r.get("run_id"), r.get("task"), r.get("model"), r.get("status"),
            r.get("exit_code"), key))
    lines += ["", "> 只汇总 run.json 中的真实字段；`macro_f1` 为空时表格显示有样本类别的平均 F1，"
              "不是把空类别当 0 分。"]
    return "\n".join(lines) + "\n"
