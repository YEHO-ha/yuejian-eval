# -*- coding: utf-8 -*-
"""Controlled tool registry. Every tool is local, read-only with respect to the engine,
and writes only under the agent run directory.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from .contracts import AgentError
from .tool_inventory import assert_agent_tool, render_tool_cards, select_tools, tool_catalog

REPO_ROOT = Path(__file__).resolve().parents[1]


def _py():
    return sys.executable or "python3"


def assert_tool_allowed(name):
    assert_agent_tool(name)


def build_commands(spec, run_dir):
    """Return a list of {name, argv} for the spec. No shell=True, no training."""
    run_dir = str(run_dir)
    task = spec["task"]
    if task == "relation_eval":
        report = os.path.join(run_dir, "report.json")
        preds = os.path.join(run_dir, "predictions.jsonl")
        label_order = list(spec.get("labels") or ["supports", "refutes", "insufficient"])
        if len(label_order) == 2:
            # The frozen CLI accepts only the full three-label order.  The
            # binary view is produced afterwards by binary_projection.py.
            label_order = ["supports", "refutes", "insufficient"]
        return [{
            "name": "relation_eval",
            "argv": [
                _py(), str(REPO_ROOT / "yuejian_eval.py"), spec["dataset"],
                "--local-model", spec["model_path"],
                "--label-order", ",".join(label_order),
                "--device", spec.get("device", "cuda"),
                "--max-length", str(int(spec.get("max_length", 384))),
                "--report", report,
                "--save-predictions", preds,
            ],
            "outputs": {"report": report, "predictions": preds},
        }]
    if task == "span_eval":
        preds = os.path.join(run_dir, "span_predictions.jsonl")
        metrics = os.path.join(run_dir, "span_metrics.json")
        md = os.path.join(run_dir, "span_report.md")
        return [
            {
                "name": "span_infer",
                "argv": [
                    _py(), "-m", "agent.span_runner",
                    "--model", spec["model_path"],
                    "--dataset", spec["dataset"],
                    "--out", preds,
                    "--max-length", str(int(spec.get("max_length", 2048))),
                    "--device", spec.get("device", "cuda"),
                    "--positive-label", str(int(spec.get("positive_label", 1))),
                ],
                "outputs": {"predictions": preds},
            },
            {
                "name": "span_eval",
                "argv": [
                    _py(), str(REPO_ROOT / "tools" / "span_eval.py"),
                    "--gold", spec["dataset"], "--pred", preds,
                    "--json-out", metrics, "--md-out", md,
                ],
                "outputs": {"metrics": metrics, "markdown": md},
            },
        ]
    if task == "compare":
        models = spec.get("models") or []
        dataset = spec.get("dataset")
        if not dataset:
            raise AgentError("compare needs dataset for real model comparison")
        args = [_py(), "-m", "agent.compare_runner", "--dataset", dataset]
        for item in models:
            args += ["--model", "%s=%s" % (item["name"], item["path"])]
        out = os.path.join(run_dir, "compare.json")
        args += ["--out", out,
                 "--labels", ",".join(spec.get("labels") or ["supports", "refutes", "insufficient"]),
                 "--max-length", str(int(spec.get("max_length", 384))),
                 "--device", spec.get("device", "cuda")]
        return [{"name": "compare_models", "argv": args, "outputs": {"compare": out}}]
    if task == "data_quality":
        out = os.path.join(run_dir, "data_quality.json")
        return [{
            "name": "data_quality",
            "argv": [_py(), "-m", "agent.data_quality_runner",
                     "--dataset", spec["dataset"], "--out", out],
            "outputs": {"quality": out},
        }]
    raise AgentError("no external command for task %r" % task)
