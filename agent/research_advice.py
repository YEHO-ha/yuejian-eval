# -*- coding: utf-8 -*-
"""Deterministic research-improvement suggestions from real experiment records.

Suggestions are prompts for the next experiment, not claims of causality.  They
only use metrics/diagnosis fields that were actually present in the artifacts and
never invent a number or a training result.
"""
from __future__ import annotations


def _num(value):
    return value if isinstance(value, (int, float)) else None


def suggestions_for_record(record):
    record = record or {}
    out = []
    if record.get("status") == "failed":
        failed = record.get("failed_steps") or []
        detail = "; ".join("%s: %s" % (s.get("name"), s.get("failure") or s.get("error"))
                           for s in failed[:3])
        return [{"priority": "P0", "action": "inspect_failure",
                 "reason": "运行失败，先看真实 artifacts，不要调参或训练。",
                 "evidence": detail or "status=failed"}]
    metrics = record.get("metrics") or {}
    diag = record.get("diagnosis") or {}
    macro = _num(metrics.get("macro_f1"))
    accuracy = _num(metrics.get("accuracy"))
    clean_fa = _num(metrics.get("clean_false_alarm_rate"))
    n_errors = _num(diag.get("n_errors"))
    supports_errors = _num(diag.get("supports_errors"))
    dominant = diag.get("dominant_error") or {}

    if macro is not None and macro < 0.8:
        out.append({"priority": "P1", "action": "error_slice_review",
                    "reason": "macro_f1 低于 0.8；先做错误切片，不要直接把低分当数据有害。",
                    "evidence": "macro_f1=%s" % macro})
    if supports_errors:
        out.append({"priority": "P1", "action": "supports_error_slice",
                    "reason": "supports 错误占比高；优先检查该类证据与标签，不先上训练。",
                    "evidence": "supports_errors=%s" % supports_errors})
    if dominant:
        out.append({"priority": "P2", "action": "inspect_dominant_confusion",
                    "reason": "混淆主方向已记录；按该方向抽样人工复核。",
                    "evidence": "%s → %s (%s)" % (dominant.get("gold"), dominant.get("predicted_as"),
                                                  dominant.get("count"))})
    if clean_fa is not None and clean_fa > 0.01:
        out.append({"priority": "P1", "action": "clean_false_alarm_review",
                    "reason": "干净样本误报偏高；先检查阈值/证据边界，不先改标签。",
                    "evidence": "clean_false_alarm_rate=%s" % clean_fa})
    if n_errors is not None and n_errors == 0:
        out.append({"priority": "P3", "action": "holdout_stability",
                    "reason": "当前切片无错误；用独立留出集复核，避免单集乐观。",
                    "evidence": "n_errors=0"})
    if not metrics:
        out.append({"priority": "P0", "action": "rerun_with_acceptance",
                    "reason": "记录没有真实指标；先重跑并验收，不能据此写结论。",
                    "evidence": "metrics missing"})
    if not diag:
        out.append({"priority": "P2", "action": "run_diagnosis",
                    "reason": "缺少诊断文件；先诊断再做数据/训练决策。",
                    "evidence": "diagnosis missing"})
    if not out:
        out.append({"priority": "P3", "action": "replicate_before_claim",
                    "reason": "单条记录不足以支持普适结论；先多 seed/留出复核。",
                    "evidence": "single record"})
    return out


def suggestions_for_records(records, model_id=None, limit=10):
    rows = [r for r in (records or []) if not model_id or r.get("model_id") == model_id]
    if not rows:
        return {"model_id": model_id, "n_records": 0, "suggestions": []}
    latest = sorted(rows, key=lambda r: r.get("recorded_at") or "")[-1]
    return {"model_id": model_id, "n_records": len(rows), "latest_run_id": latest.get("run_id"),
            "suggestions": suggestions_for_record(latest)[:int(limit)]}


def to_markdown(report):
    lines = ["# Research Improvement Suggestions", ""]
    if not report.get("n_records"):
        return "\n".join(lines + ["No records; no advice."]) + "\n"
    lines += ["- model: `%s`" % report.get("model_id"),
              "- records: %s" % report.get("n_records"),
              "- latest: `%s`" % report.get("latest_run_id"), ""]
    for item in report.get("suggestions") or []:
        lines.append("- **%s** `%s`: %s（evidence: %s）" % (
            item.get("priority"), item.get("action"), item.get("reason"), item.get("evidence")))
    lines += ["", "> 这些是下一步实验建议，不是因果结论；任何训练结论仍需 3 seed 均值±sd。"]
    return "\n".join(lines) + "\n"
