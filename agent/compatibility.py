# -*- coding: utf-8 -*-
"""Pre-execution task/dataset/model compatibility explanations."""
from __future__ import annotations

from .contracts import AgentError
from .dataset_profile import profile_dataset


class CompatibilityError(AgentError):
    """A user-facing incompatibility with machine-readable details."""

    def __init__(self, message, details=None):
        super().__init__(message)
        self.details = details or {}


def check_task_compatibility(spec, cfg=None):
    """Return a compatibility record; raise before execution if impossible."""
    task = spec.get("task")
    dataset_ref = spec.get("dataset")
    if task in ("relation_eval", "span_eval", "data_quality") and dataset_ref:
        try:
            profile = profile_dataset(dataset_ref, cfg=cfg)
        except Exception as exc:
            raise CompatibilityError("无法读取数据集能力描述：%s" % exc,
                                      {"code": "dataset_unreadable", "task": task,
                                       "dataset": dataset_ref})
        support = (profile.get("task_support") or {}).get(task) or {}
        if not support.get("ok"):
            raise CompatibilityError(
                "数据集与任务不兼容：%s。%s。可选任务：%s" % (
                    dataset_ref, support.get("reason") or "字段不足",
                    ", ".join(profile.get("suggested_tasks") or []) or "无"),
                {"code": "dataset_task_incompatible", "task": task, "dataset": dataset_ref,
                 "fields": profile.get("fields"), "mapping_confidence": profile.get("mapping_confidence"),
                 "suggested_tasks": profile.get("suggested_tasks") or [],
                 "reason": support.get("reason")})
        return {"ok": True, "task": task, "dataset": profile["path"],
                "mapping": profile.get("mapping"), "mapping_confidence": profile.get("mapping_confidence")}
    if task == "compare" and dataset_ref:
        profile = profile_dataset(dataset_ref, cfg=cfg)
        # compare needs a dataset that can be scored; intentionally accept data_quality only
        # when no relation/span task is requested.
        return {"ok": True, "task": task, "dataset": profile["path"],
                "mapping": profile.get("mapping"), "mapping_confidence": profile.get("mapping_confidence")}
    return {"ok": True, "task": task, "dataset": dataset_ref}
