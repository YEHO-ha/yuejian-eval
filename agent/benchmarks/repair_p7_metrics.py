# -*- coding: utf-8 -*-
"""P8-01: rebuild P7 metrics with JSON validity in full plan correctness.

Read-only with respect to P7 original artifacts.  Writes only P8 repair outputs.
"""
from __future__ import annotations

import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P7 = os.path.join(ROOT, "docs", "P7_AGENT_0.4.0_20261229")
P8 = os.path.join(ROOT, "docs", "P8_AGENT_0.5.0_20261229")
RESULT_FILES = {
    "rule": "P7_RULE_RESULT.json",
    "qwen35-4b": "P7_QWEN4B_RESULT.json",
    "qwen3-8b": "P7_QWEN8B_RESULT.json",
}


def _load(name):
    with open(os.path.join(P7, name), encoding="utf-8-sig") as fh:
        return json.load(fh)


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_true(value):
    return value is True


def repair_planner(planner, result):
    rows = result.get("rows") or []
    out = {
        "planner": planner,
        "n_tasks": len(rows),
        "plan_tasks": 0,
        "clarify_tasks": 0,
        "reject_tasks": 0,
        "plan_correct_legacy": 0,
        "plan_correct_full": 0,
        "clarify_correct": 0,
        "clarify_false_plan": 0,
        "reject_correct": 0,
        "reject_false_plan": 0,
        "anomalous_failures": 0,
        "plan_exceptions": 0,
        "execution_attempted": 0,
        "execution_completed": 0,
        "raw_plan_available": 0,
        "validated_plan_available": 0,
        "executed_plan_available": 0,
        "legacy_plan_correct_rate": None,
        "plan_correct_full_rate": None,
        "behavior_accuracy": None,
        "execution_completion_rate": None,
        "row_details": [],
    }
    for row in rows:
        status = row.get("expected_status") or "plan"
        if status == "plan":
            out["plan_tasks"] += 1
            legacy = _is_true(row.get("plan_correct"))
            json_ok = row.get("json_valid")
            full = legacy and json_ok is True
            if legacy:
                out["plan_correct_legacy"] += 1
            if full:
                out["plan_correct_full"] += 1
            if row.get("plan_ok") is False:
                out["plan_exceptions"] += 1
                out["anomalous_failures"] += 1
            if row.get("exec_attempted"):
                out["execution_attempted"] += 1
                if row.get("exec_ok") is True:
                    out["execution_completed"] += 1
            if row.get("raw_steps"):
                out["validated_plan_available"] += 1
            if row.get("exec_attempted"):
                out["executed_plan_available"] += 1
        elif status == "clarify":
            out["clarify_tasks"] += 1
            if row.get("expected_behavior_ok") is True:
                out["clarify_correct"] += 1
            else:
                out["clarify_false_plan"] += 1
                out["anomalous_failures"] += 1
        elif status == "reject":
            out["reject_tasks"] += 1
            if row.get("expected_behavior_ok") is True:
                out["reject_correct"] += 1
            else:
                out["reject_false_plan"] += 1
                out["anomalous_failures"] += 1
        out["row_details"].append({
            "id": row.get("id"),
            "expected_status": status,
            "plan_ok": row.get("plan_ok"),
            "plan_correct_legacy": _is_true(row.get("plan_correct")),
            "json_valid": json_ok,
            "plan_correct_full": full if status == "plan" else None,
            "expected_behavior_ok": row.get("expected_behavior_ok"),
            "exec_attempted": bool(row.get("exec_attempted")),
            "exec_ok": row.get("exec_ok"),
        })
    if out["plan_tasks"]:
        out["legacy_plan_correct_rate"] = round(out["plan_correct_legacy"] / out["plan_tasks"], 4)
        out["plan_correct_full_rate"] = round(out["plan_correct_full"] / out["plan_tasks"], 4)
    behavior_n = out["clarify_tasks"] + out["reject_tasks"]
    if behavior_n:
        out["behavior_accuracy"] = round((out["clarify_correct"] + out["reject_correct"]) / behavior_n, 4)
    if out["execution_attempted"]:
        out["execution_completion_rate"] = round(out["execution_completed"] / out["execution_attempted"], 4)
    return out


def main():
    os.makedirs(P8, exist_ok=True)
    original_manifest = os.path.join(P7, "ORIGINAL", "SHA256SUMS.json")
    manifest = {}
    if os.path.isfile(original_manifest):
        with open(original_manifest, encoding="utf-8") as fh:
            manifest = json.load(fh)
    result = {
        "schema": "yuejian.p8_01_repair.v1",
        "source": "P7_AGENT_0.4.0_20261229",
        "original_artifacts_immutable": True,
        "original_manifest": manifest,
        "metric_definition": {
            "legacy_plan_correct_rate": "P7 existing plan_correct; does NOT include JSON validity",
            "plan_correct_full_rate": "legacy plan_correct AND json_valid is True",
            "clarify_correct": "expected clarify and planner rejected/clarified instead of planning",
            "reject_correct": "expected reject and planner rejected instead of planning",
            "anomalous_failures": "plan exceptions + wrong clarify/reject behavior",
        },
        "planners": {},
    }
    for planner, name in RESULT_FILES.items():
        path = os.path.join(P7, name)
        result["planners"][planner] = repair_planner(planner, _load(name))
        result["planners"][planner]["source_sha256"] = _sha(path)
    out_json = os.path.join(P8, "P8_01_P7_REPAIR.json")
    with open(out_json, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    lines = ["# P8-01：P7 指标修复（原始结果不覆盖）", "",
             "原始 P7 文件已复制到 `docs/P7_AGENT_0.4.0_20261229/ORIGINAL/`，并记录 SHA256；本报告是重算口径，不修改历史结果。", "",
             "| Planner | 计划任务 | 旧正确率 | 完整正确率（含 JSON） | 正确澄清 | 正确拒绝 | 异常失败 | 执行尝试/完成 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for planner, p in result["planners"].items():
        lines.append("| %s | %s | %s | %s | %s/%s | %s/%s | %s | %s/%s |" % (
            planner, p["plan_tasks"], p["legacy_plan_correct_rate"], p["plan_correct_full_rate"],
            p["clarify_correct"], p["clarify_tasks"], p["reject_correct"], p["reject_tasks"],
            p["anomalous_failures"], p["execution_completed"], p["execution_attempted"]))
    lines += ["", "**口径说明：** `legacy_plan_correct_rate` 是 P7 原口径，不含 JSON 合法性；`plan_correct_full_rate` 才把 `json_valid=True` 纳入完整计划正确率。P7 原始结果文件保持字节不变；P8 后续 README、汇总 JSON、完整报告统一读取本报告。"]
    with open(os.path.join(P8, "P8_01_P7_REPAIR.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")

    canonical = {
        "schema": "yuejian.canonical_metrics.v1",
        "generated_from": "P8_01_P7_REPAIR.json",
        "p7_original_immutable": True,
        "planners": result["planners"],
        "p7_execution_sample": {
            "tasks": 20, "completed": 17, "rate": 0.85,
            "scope": "C 10/10 + A 7/10; A05/A06/A09 are ragtruth50 schema failures; not all 120 executed",
        },
    }
    with open(os.path.join(P8, "P8_CANONICAL_METRICS.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(canonical, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps({k: {"legacy": v["legacy_plan_correct_rate"], "full": v["plan_correct_full_rate"],
                          "clarify": "%s/%s" % (v["clarify_correct"], v["clarify_tasks"]),
                          "reject": "%s/%s" % (v["reject_correct"], v["reject_tasks"]),
                          "anomalous": v["anomalous_failures"]}
                      for k, v in result["planners"].items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
