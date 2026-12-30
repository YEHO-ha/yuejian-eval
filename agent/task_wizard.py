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

WIZARD_TASKS = ("relation_eval", "span_eval", "compare", "diagnose", "data_quality",
                "text_classification", "nli", "image_anomaly", "pointcloud_registration")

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
    "text_classification": {"text": ["text", "sentence", "content"],
                            "label": ["gold", "label", "target"]},
    "nli": {"premise": ["premise", "sentence1", "context"],
            "hypothesis": ["hypothesis", "sentence2", "query"],
            "label": ["gold", "label", "source_label"]},
    "image_anomaly": {"image": ["image", "image_path", "path"],
                      "label": ["label", "gold"],
                      "score": ["score", "anomaly_score"],
                      "mask": ["mask", "mask_path", "ground_truth_mask"],
                      "heatmap": ["heatmap", "heatmap_path", "anomaly_map"]},
    "pointcloud_registration": {"id": ["id", "pair_id"],
                                "pred_transform": ["pred_transform", "estimated_transform"],
                                "gt_transform": ["gt_transform", "ground_truth_transform"],
                                "pred_correspondences": ["pred_correspondences", "correspondences"],
                                "gt_correspondences": ["gt_correspondences"]},
}
METRIC_DEFAULTS = {"relation_eval": ["accuracy", "macro_f1", "per_class"],
                   "span_eval": ["char_precision", "char_recall", "char_f1"],
                   "data_quality": ["n_rows", "fields", "duplicate_ids", "missing"],
                   "compare": ["per_class_delta", "mcnemar"],
                   "diagnose": ["error_clusters", "contamination"],
                   "text_classification": ["accuracy", "macro_f1", "per_class", "confusion"],
                   "nli": ["accuracy", "macro_f1", "per_class", "confusion"],
                   "image_anomaly": ["image_auroc", "image_ap", "pixel_auroc",
                                     "pixel_ap", "fpr_at_threshold", "miss_rate_at_threshold"],
                   "pointcloud_registration": ["inlier_ratio", "feature_matching_recall",
                                               "registration_recall", "rotation_error_deg",
                                               "translation_error"]}
TASK_METRIC_PLUGIN = {"relation_eval": "classification_metrics",
                      "text_classification": "classification_metrics",
                      "nli": "classification_metrics",
                      "span_eval": "char_span_metrics",
                      "image_anomaly": "anomaly_detection_metrics",
                      "pointcloud_registration": "pointcloud_registration_metrics"}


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
    if task not in WIZARD_TASKS:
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
    gpu_required = bool(model and task in ("relation_eval", "span_eval")) or task == "image_anomaly"
    registry = default_registry()
    wanted_plugin = TASK_METRIC_PLUGIN.get(task)
    metric_plugins = [p["id"] for p in registry.list("metric")
                      if not wanted_plugin or p["id"] == wanted_plugin]
    task_label = {"relation_eval": "三态关系评测", "span_eval": "字符跨度评测",
                  "data_quality": "数据质量检查", "compare": "模型对比",
                  "diagnose": "诊断", "text_classification": "文本分类",
                  "nli": "NLI 推理", "image_anomaly": "图像异常检测",
                  "pointcloud_registration": "点云配准"}.get(task, "评测")
    plan_text = "用 %s 在 %s 上做%s" % (model_id or "模型", dataset, task_label)
    preview = None
    if not missing and compatible and task in TASK_TYPES:
        try:
            preview = plan_task(plan_text, planner="rule", cfg=cfg)
        except AgentError as exc:
            preview = {"error": str(exc), "requires_more_input": True}
    elif not missing and compatible:
        preview = {"status": "generic_eval", "task": task,
                   "message": "use generic-eval with the mapped fields and selected metric plugin"}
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
