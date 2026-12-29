# -*- coding: utf-8 -*-
"""Small, deterministic dynamic-replanning policy.

It proposes next actions; it never executes them without a new user confirmation.
"""
from __future__ import annotations


def replan_after_failure(run, failure=None, diagnosis=None, attempted=None):
    """Return a bounded, safety-preserving replan proposal.

    The proposal never expands permissions, changes raw data/gold labels, or
    starts training.  Execution remains a separate confirmed action.
    """
    failure = failure or {}
    cls = failure.get("class") or "unknown"
    attempted = list(attempted or [])
    if cls in ("security_violation", "permission_denied", "contract_invalid"):
        return {"decision": "stop", "actions": [],
                "reason": "失败属于权限/安全/契约问题，禁止通过重规划扩大权限；请人工检查。"}
    if cls in ("missing_parameter", "invalid_path", "dataset_invalid", "model_missing"):
        return {"decision": "repair_inputs",
                "actions": ["inspect_model", "inspect_dataset", "ask_user"],
                "reason": "输入/路径/模型/数据集缺失或无效；先补齐真实输入，不重试原命令。"}
    if cls in ("timeout", "resource_exhausted", "transient"):
        return {"decision": "retry_same_plan_once",
                "actions": ["inspect_resources", "retry_same_plan_once"],
                "reason": "瞬时/资源类失败；允许同计划有界重试一次，不改变权限、数据或口径。"}
    if cls == "process_failed":
        return {"decision": "inspect_and_retry_once",
                "actions": ["inspect_run_artifacts", "inspect_dataset", "retry_same_plan_once"],
                "reason": "子进程失败；先读 stderr/run.json 再决定是否同计划有界重试。"}
    if cls == "unknown":
        return {"decision": "stop_and_inspect",
                "actions": ["inspect_run_artifacts", "diagnose"],
                "reason": "失败类别未知；停止自动重试，保留现场供人工检查。"}
    return {"decision": "stop_and_inspect", "actions": ["diagnose"],
            "reason": "失败需要人工判断；不自动扩大范围。"}


def propose_next(run, diagnosis=None):
    status = run.get("status")
    if status == "failed":
        failed = next((s for s in (run.get("steps") or [])
                       if s.get("status") == "failed"), {})
        failure = failed.get("failure")
        if not failure:
            # Backward-compatible safe default for callers that only know a
            # failed status and not a machine-readable failure classification.
            return {"decision": "stop_and_inspect",
                    "actions": ["inspect_model", "inspect_dataset"],
                    "reason": "执行失败；先确认路径、模型文件和数据集，不重试未知命令。"}
        return replan_after_failure(run, failure, diagnosis)
    if status == "budget_exhausted":
        return {"decision": "pause_and_inspect",
                "actions": ["inspect_run_artifacts", "resume_from_checkpoint"],
                "reason": "预算耗尽；检查断点后由用户确认恢复，不无限循环。"}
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

