# -*- coding: utf-8 -*-
"""Deterministic markdown report from raw run + diagnosis artifacts."""
from __future__ import annotations

import json
import os


def _metric_lines(metrics):
    if not metrics:
        return ["- 指标：未产生（运行未完成或缺少报告）"]
    lines = []
    keys = ("total", "coverage", "scored", "macro_f1", "n_rows", "precision", "recall", "f1",
            "char_tp", "char_fp", "char_fn", "gold_unknown", "unknown", "failed", "partial")
    for key in keys:
        if key in metrics and metrics[key] is not None:
            lines.append("- %s: `%s`" % (key, metrics[key]))
    per_class = metrics.get("per_class")
    if isinstance(per_class, dict):
        for label, values in per_class.items():
            if isinstance(values, dict):
                lines.append("- `%s`: precision=`%s`, recall=`%s`, f1=`%s`" % (
                    label, values.get("precision"), values.get("recall"), values.get("f1")))
    if metrics.get("macro_f1") is None and per_class:
        lines.append("- 注意：`macro_f1` 为空是因为存在 gold 样本为 0 的类别；不要把它当成 0 分，"
                     "请按有样本类别分别看 P/R/F1。")
    return lines or ["- 指标：报告存在但没有可识别的指标字段"]


def build_markdown(run, diagnosis=None):
    lines = ["# Evaluation Agent Run", "",
             "- run_id: `%s`" % run.get("run_id"),
             "- task: `%s`" % run.get("task"),
             "- status: `%s`" % run.get("status"),
             "- exit_code: `%s`" % run.get("exit_code"),
             "- model: `%s`" % (run.get("model_id") or run.get("model_path")),
             "- dataset: `%s`" % run.get("dataset"),
             ""]
    if run.get("error"):
        lines += ["## Failure", "", "- %s" % run["error"], ""]
    lines += ["## Metrics", ""] + _metric_lines(run.get("metrics")) + [""]
    raw = run.get("raw") or {}
    if raw:
        lines += ["## Raw artifacts", ""]
        for k, v in raw.items():
            lines.append("- %s: `%s`" % (k, v))
        lines.append("")
    if diagnosis:
        lines += ["## Error diagnosis", "",
                  "- n_items: `%s`" % (diagnosis.get("n_items", diagnosis.get("n_rows"))),
                  "- n_errors: `%s`" % (diagnosis.get("n_errors", 0)), ""]
        if "supports_errors" in diagnosis:
            lines.append("- supports_errors: `%s`" % diagnosis.get("supports_errors"))
            lines.append("")
        if "mean_char_f1" in diagnosis:
            lines += ["- mean_char_f1: `%s`" % diagnosis.get("mean_char_f1"),
                      "- missed_chars: `%s`" % diagnosis.get("missed_chars"),
                      "- overpredicted_chars: `%s`" % diagnosis.get("overpredicted_chars"), ""]
        dom = diagnosis.get("dominant_error")
        if dom:
            lines.append("- dominant: `%s -> %s` (%s, %s)" % (
                dom.get("gold"), dom.get("predicted_as"), dom.get("count"), dom.get("share_of_errors")))
            lines.append("")
        if diagnosis.get("errors"):
            lines += ["### Error examples", ""]
            for e in diagnosis["errors"][:8]:
                lines.append("- `%s`: gold=`%s`, pred=`%s`%s" % (
                    e.get("id"), e.get("gold"), e.get("prediction"),
                    (" — " + e.get("claim", "")) if e.get("claim") else ""))
            lines.append("")
    lines += ["## Provenance", "",
              "- engine_sha_before: `%s`" % json.dumps(run.get("engine_sha_before"), ensure_ascii=False),
              "- engine_sha_after: `%s`" % json.dumps(run.get("engine_sha_after"), ensure_ascii=False),
              "", "> 本报告只从上述真实 run 产物生成；没有产生指标时不补造数字。"]
    return "\n".join(lines) + "\n"


def write_report(run, diagnosis, out_path):
    md = build_markdown(run, diagnosis)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md)
    return out_path
