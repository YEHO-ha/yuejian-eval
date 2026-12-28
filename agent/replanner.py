# -*- coding: utf-8 -*-
"""Small, deterministic dynamic-replanning policy.

It proposes next actions; it never executes them without a new user confirmation.
"""
from __future__ import annotations


def propose_next(run, diagnosis=None):
    status = run.get("status")
    if status == "failed":
        return {"decision": "stop_and_inspect",
                "actions": ["inspect_model", "inspect_dataset"],
                "reason": "执行失败；先确认路径、模型文件和数据集，不重试未知命令。"}
    if status == "planned":
        return {"decision": "await_confirmation", "actions": ["run"], "reason": "计划已生成，等待确认执行。"}
    metrics = run.get("metrics") or {}
    actions = ["report"]
    if diagnosis is None:
        actions.insert(0, "diagnose")
    if diagnosis and diagnosis.get("dominant_error", {}).get("gold") == "supports":
        actions.append("supports_error_slice")
    macro = metrics.get("macro_f1")
    if isinstance(macro, (int, float)) and macro < 0.8:
        actions.append("data_label_audit")
    return {"decision": "continue_diagnosis", "actions": actions,
            "reason": "运行成功；先诊断错误切片，再决定是否投入数据/训练。"}
