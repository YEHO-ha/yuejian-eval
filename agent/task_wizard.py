# -*- coding: utf-8 -*-
"""GUI task wizard and field-mapping helpers for P9-07.

The wizard turns a dataset/model selection into actionable fields, compatibility
facts, metrics and a preview plan.  It never silently guesses a missing required
field: missing fields are returned to the GUI for the user to fill.
"""
from __future__ import annotations

import os

from .config import load_config
from .contracts import AgentError, TASK_TYPES
from .dataset_adapters import read_rows
from .planner import plan_task
from .plugins import default_registry

FIELD_CANDIDATES = {
    "relation_eval": {"claim": ["claim", "query", "question", "text"],
                      "evidence": ["evidence", "context", "passage", "document"],
                      "gold": ["gold", "label", "reference.relation", "answer"]},
    "span_eval": {"text": ["text", "response", "answer"],
                  "context": ["context", "evidence", "passage"],
                  "gold_spans": ["gold_spans", "spans", "harm_spans"]},
    "data_quality": {},
    "compare": {"claim": ["claim", "text"], "evidence": ["evidence", "context"],
                "gold": ["gold", "label"]},
    "diagnose": {},
}
METRIC_DEFAULTS = {"relation_eval": ["accuracy", "macro_f1", "per_class"],
                   "span_eval": ["char_precision", "char_recall", "char_f1"],
                   "data_quality": ["n_rows", "fields", "duplicate_ids", "missing"],
                   "compare": ["per_class_delta", "mcnemar"],
                   "diagnose": ["error_clusters", "contamination"]}


def _resolve(dataset, cfg):
    return (cfg.get("datasets") or {}).get(dataset, dataset)


def _mapping(fields, task):
    """Map logical fields to real dataset columns without fabricating any."""
    mapping = {}
    missing = []
    for logical, candidates in FIELD_CANDIDATES.get(task, {}).items():
        found = next((c for c in candidates if c in fields), None)
        if found:
            mapping[logical] = found
        else:
            missing.append(logical)
    return mapping, missing


def build_wizard(dataset, task="relation_eval", model_id=None, cfg=None):
    cfg = cfg or load_config()
    if task not in TASK_TYPES:
        raise AgentError("unsupported task for wizard: %s" % task)
    path = _resolve(dataset, cfg)
    if not path or not os.path.isfile(path):
        return {"ok": False, "status": "blocked", "reason": "dataset file does not exist",
                "dataset": dataset, "task": task, "missing_fields": ["dataset"]}
    rows = read_rows(path, limit=5).rows
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    mapping, missing = _mapping(fields, task)
    # For data_quality only existence is required; do not require relation fields.
    if task == "data_quality":
        missing = []
    model = (cfg.get("models") or {}).get(model_id) if model_id else None
    compatible = True
    model_reason = None
    if model_id:
        if not model:
            compatible = False
            model_reason = "model is not in the configured allow-list"
        elif model.get("task") != task and task in ("relation_eval", "span_eval"):
            compatible = False
            model_reason = "model is configured for %s, not %s" % (model.get("task"), task)
    gpu_required = bool(model and task in ("relation_eval", "span_eval"))
    registry = default_registry()
    metric_plugins = [p["id"] for p in registry.list("metric")
                      if task in ("relation_eval", "span_eval", "compare", "data_quality", "diagnose")]
    plan_text = "用 %s 在 %s 上做%s" % (model_id or "模型", dataset,
                                       {"relation_eval": "三态关系评测", "span_eval": "字符跨度评测",
                                        "data_quality": "数据质量检查", "compare": "模型对比",
                                        "diagnose": "诊断"}.get(task, "评测"))
    preview = None
    if not missing and compatible:
        try:
            preview = plan_task(plan_text, planner="rule", cfg=cfg)
        except AgentError as exc:
            preview = {"error": str(exc), "requires_more_input": True}
    return {
        "ok": not missing and compatible,
        "status": "ready" if not missing and compatible else "needs_input",
        "task": task, "dataset": dataset, "dataset_path": os.path.abspath(path),
        "field_names": fields,
        "field_mapping": mapping,
        "missing_fields": missing,
        "metrics": METRIC_DEFAULTS.get(task, []),
        "metric_plugins": metric_plugins,
        "gpu_required": gpu_required,
        "model_compatibility": {"compatible": compatible, "reason": model_reason},
        "plan_preview": preview,
        "plugin_count": len(registry.list()),
    }
