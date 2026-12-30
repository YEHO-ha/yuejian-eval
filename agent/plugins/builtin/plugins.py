# -*- coding: utf-8 -*-
"""Built-in plugin implementations.

These wrap existing, already-tested Agent primitives instead of duplicating the
frozen research engine.  Each manifest names its independent test module so a
registry can reject a plugin that has no test coverage.
"""
from __future__ import annotations

import json
import os

from ..base import (TaskAdapter, DatasetAdapter, ModelAdapter, MetricPlugin,
                    DiagnosticPlugin, ReportPlugin, PluginManifest)


def _manifest(pid, kind, version, contract, capabilities, permissions, tests,
              dependencies=None, provenance=""):
    return PluginManifest(
        id=pid, version=version, kind=kind, contract=contract,
        capabilities=capabilities, dependencies=list(dependencies or []),
        permissions=list(permissions), tests=list(tests), provenance=provenance)


class RelationTaskPlugin(TaskAdapter):
    manifest = _manifest(
        "relation_eval", "task", "1.0.0",
        {"input": {"task": "string", "model_id": "string", "dataset": "string", "labels": "array"},
         "output": {"steps": "array", "task": "string"}},
        {"tasks": ["relation_eval"], "binary_projection": True},
        ["read_dataset", "write_run_dir", "load_model"],
        ["test_p9_plugins.py::P9PluginTest.test_task_adapter_contracts"],
        provenance="wraps agent.planner.steps_for and frozen CLI contract")

    def supports(self, task_spec):
        return isinstance(task_spec, dict) and task_spec.get("task") == "relation_eval"


class CompareTaskPlugin(TaskAdapter):
    manifest = _manifest(
        "compare", "task", "1.0.0",
        {"input": {"task": "compare", "models": "array", "dataset": "string"},
         "output": {"steps": "array", "task": "compare"}},
        {"tasks": ["compare"], "min_models": 2},
        ["read_dataset", "write_run_dir", "load_model"],
        ["test_p9_plugins.py::P9PluginTest.test_task_adapter_contracts"],
        provenance="wraps agent.compare_runner")

    def supports(self, task_spec):
        return isinstance(task_spec, dict) and task_spec.get("task") == "compare"


class DatasetAdapterPlugin(DatasetAdapter):
    manifest = _manifest(
        "jsonl_dataset", "dataset", "1.0.0",
        {"input": {"path": "string", "limit": "integer?"},
         "output": {"rows": "array", "format": "jsonl", "n_rows": "integer"}},
        {"formats": ["jsonl"], "id_field": "id"},
        ["read_dataset"],
        ["test_p9_adapters.py::DatasetAdapterTest.test_jsonl_adapter"],
        provenance="wraps agent.dataset_adapters.JsonlDatasetAdapter")

    def supports(self, path):
        return str(path).lower().endswith(".jsonl")

    def read(self, path, limit=None):
        from ...dataset_adapters import JsonlDatasetAdapter
        return JsonlDatasetAdapter().read(path, limit=limit)


class PrecomputedModelPlugin(ModelAdapter):
    manifest = _manifest(
        "precomputed_predictions", "model", "1.0.0",
        {"input": {"rows": "array", "predictions_path": "string"},
         "output": {"predictions": "array"}},
        {"execution": "precomputed", "needs_gpu": False, "network": False},
        ["read_dataset", "load_model"],
        ["test_p9_adapters.py::ModelAdapterTest.test_precomputed_no_gpu"],
        provenance="external prediction join; no model weights or GPU")
    needs_gpu = False

    def predict(self, rows, task):
        path = (task or {}).get("predictions_path") or (task or {}).get("predictions")
        if not path or not os.path.isfile(path):
            raise ValueError("precomputed predictions file is missing")
        preds = {}
        with open(path, encoding="utf-8-sig") as fh:
            for line in fh:
                if line.strip():
                    row = json.loads(line)
                    preds[str(row.get("id"))] = row
        return [preds.get(str(row.get("id")), {"id": row.get("id"), "status": "missing"}) for row in rows]


class ClassificationMetricPlugin(MetricPlugin):
    manifest = _manifest(
        "classification_metrics", "metric", "1.0.0",
        {"input": {"pairs": "array", "task": "object?"},
         "output": {"accuracy": "number", "macro_f1": "number", "per_class": "object"}},
        {"metrics": ["accuracy", "macro_f1"], "modalities": ["text", "image"]},
        ["read_dataset"], ["test_p9_plugins.py::P9PluginTest.test_metric_contracts"],
        provenance="wraps agent.generic_eval classification metrics")

    def compute(self, pairs, task=None):
        from ...generic_eval import _classification_metrics
        return _classification_metrics(pairs)


class CharSpanMetricPlugin(MetricPlugin):
    manifest = _manifest(
        "character_span_metrics", "metric", "1.0.0",
        {"input": {"pairs": "array"}, "output": {"char_precision": "number", "char_f1": "number"}},
        {"metrics": ["char_precision", "char_recall", "char_f1"], "modalities": ["text"]},
        ["read_dataset"], ["test_p9_plugins.py::P9PluginTest.test_metric_contracts"],
        provenance="wraps agent.generic_eval character-span metrics")

    def compute(self, pairs, task=None):
        from ...generic_eval import _span_metrics
        return _span_metrics(pairs)


class ImageClassificationMetricPlugin(MetricPlugin):
    manifest = _manifest(
        "image_classification_metrics", "metric", "1.0.0",
        {"input": {"pairs": "[gold_label,pred_label]"},
         "output": {"accuracy": "number", "macro_f1": "number"}},
        {"metrics": ["accuracy", "macro_f1"], "modalities": ["image"]},
        ["read_dataset"], ["test_p9_plugins.py::P9PluginTest.test_image_and_pointcloud_metrics"],
        provenance="deterministic image classification metric; no text logic")

    def compute(self, pairs, task=None):
        return ClassificationMetricPlugin().compute(pairs, task)


class AnomalyDetectionMetricPlugin(MetricPlugin):
    manifest = _manifest(
        "anomaly_detection_metrics", "metric", "1.0.0",
        {"input": {"pairs": "[{score,label}]"},
         "output": {"image_auroc": "number", "pixel_auroc": "number?"}},
        {"metrics": ["image_auroc", "pixel_auroc"], "modalities": ["image"]},
        ["read_dataset"], ["test_p9_plugins.py::P9PluginTest.test_image_and_pointcloud_metrics"],
        provenance="deterministic AUROC implementation; no text diagnostics")

    @staticmethod
    def _auroc(scored):
        pos = [s for s, y in scored if int(y) == 1]
        neg = [s for s, y in scored if int(y) == 0]
        if not pos or not neg:
            return None
        wins = 0.0
        for p in pos:
            for n in neg:
                wins += 1.0 if p > n else (0.5 if p == n else 0.0)
        return wins / (len(pos) * len(neg))

    @staticmethod
    def _ap(scored):
        pos = [s for s, y in scored if int(y) == 1]
        neg = [s for s, y in scored if int(y) == 0]
        if not pos:
            return None
        # average precision over descending score order (tie-aware)
        ordered = sorted(scored, key=lambda x: x[0], reverse=True)
        tp = fp = 0
        points = []
        for score, label in ordered:
            if int(label) == 1:
                tp += 1
            else:
                fp += 1
            points.append((tp / float(tp + fp), tp / float(len(pos))))
        return sum(p for _, p in points) / len(points) if points else None

    def compute(self, pairs, task=None):
        scored = []
        pixel_scored = []
        for item in pairs or []:
            if not isinstance(item, dict):
                continue
            if item.get("score") is not None and item.get("label") is not None:
                scored.append((float(item["score"]), int(item["label"])))
            ps = item.get("pixel_scores")
            pl = item.get("pixel_labels")
            if isinstance(ps, list) and isinstance(pl, list) and len(ps) == len(pl):
                pixel_scored.extend((float(s), int(y)) for s, y in zip(ps, pl))
        threshold = (task or {}).get("threshold")
        if threshold is None:
            threshold = (task or {}).get("anomaly_threshold")
        fpr = miss = None
        if threshold is not None and scored:
            positives = [s for s, y in scored if int(y) == 1]
            negatives = [s for s, y in scored if int(y) == 0]
            fpr = (sum(1 for s in negatives if s >= float(threshold)) / float(len(negatives))
                   if negatives else None)
            miss = (sum(1 for s in positives if s < float(threshold)) / float(len(positives))
                    if positives else None)
        return {"image_auroc": self._auroc(scored), "image_ap": self._ap(scored),
                "pixel_auroc": self._auroc(pixel_scored), "pixel_ap": self._ap(pixel_scored),
                "fpr_at_threshold": fpr, "miss_rate_at_threshold": miss,
                "threshold": threshold, "n_scored": len(scored), "n_pixels": len(pixel_scored),
                "note": "image/pixel metrics use external scores and reference labels; masks are not fabricated."}


class PointCloudRegistrationMetricPlugin(MetricPlugin):
    manifest = _manifest(
        "pointcloud_registration_metrics", "metric", "1.0.0",
        {"input": {"pairs": "[{rmse,inlier_ratio,registered}]"},
         "output": {"rmse": "number", "registration_recall": "number"}},
        {"metrics": ["rmse", "inlier_ratio", "registration_recall"], "modalities": ["pointcloud"]},
        ["read_dataset"], ["test_p9_plugins.py::P9PluginTest.test_image_and_pointcloud_metrics"],
        provenance="deterministic registration metric; no text logic")

    def compute(self, pairs, task=None):
        rows = [r for r in pairs or [] if isinstance(r, dict)]
        if not rows:
            return {"rmse": None, "inlier_ratio": None, "registration_recall": None,
                    "feature_matching_recall": None, "rotation_error_deg": None,
                    "translation_error": None, "n": 0}
        def mean(key):
            values = [float(r[key]) for r in rows if r.get(key) is not None]
            return round(sum(values) / len(values), 6) if values else None
        registered = [bool(r.get("registered")) for r in rows if r.get("registered") is not None]
        if not registered:
            eligible = [r for r in rows
                        if r.get("rotation_error_deg") is not None and r.get("translation_error") is not None]
            registered = [float(r["rotation_error_deg"]) < 5.0 and float(r["translation_error"]) < 0.3
                          for r in eligible]
        return {"rmse": mean("rmse"),
                "inlier_ratio": mean("inlier_ratio"),
                "feature_matching_recall": mean("feature_matching_recall"),
                "rotation_error_deg": mean("rotation_error_deg"),
                "translation_error": mean("translation_error"),
                "registration_recall": (round(sum(1 for x in registered if x) / float(len(registered)), 6)
                                         if registered else None),
                "n": len(rows)}


class TextRelationDiagnosticPlugin(DiagnosticPlugin):
    manifest = _manifest(
        "text_relation_diagnostics", "diagnostic", "1.0.0",
        {"input": {"rows": "array", "metrics": "object"},
         "output": {"findings": "array", "blocked": "array"}},
        {"diagnostics": ["cross_language", "evidence_sufficiency", "contamination", "paired_compare", "error_clusters"],
         "modalities": ["text"]},
        ["read_dataset"], ["test_p9_plugins.py::P9PluginTest.test_diagnostic_contract"],
        provenance="wraps agent.research_diagnose functions")

    def diagnose(self, rows, metrics, task=None):
        from ...research_diagnose import error_clusters, contamination_audit
        findings = []
        clusters = error_clusters(rows or [])
        findings.append({"kind": "error_clusters", "value": clusters})
        try:
            clean = contamination_audit(rows or [])
            findings.append({"kind": "contamination", "value": clean})
        except Exception as exc:
            return {"findings": findings, "blocked": [{"kind": "contamination", "reason": str(exc)}],
                    "note": "all findings are associations over real rows, not causal claims"}
        return {"findings": findings, "blocked": [],
                "note": "all findings are associations over real rows, not causal claims"}


class ImageDiagnosticPlugin(DiagnosticPlugin):
    manifest = _manifest(
        "image_classification_diagnostics", "diagnostic", "1.0.0",
        {"input": {"rows": "array", "metrics": "object"},
         "output": {"findings": "array"}},
        {"diagnostics": ["confusion", "confidence", "per_class_errors"], "modalities": ["image"]},
        ["read_dataset"], ["test_p9_plugins.py::P9PluginTest.test_image_diagnostic_contract"],
        provenance="image-specific diagnostics; does not use text rules")

    def diagnose(self, rows, metrics, task=None):
        pairs = [(str(r.get("gold")), str(r.get("prediction"))) for r in rows or []]
        wrong = [{"id": r.get("id"), "gold": r.get("gold"), "prediction": r.get("prediction")}
                 for r in rows or [] if r.get("gold") is not None and str(r.get("gold")) != str(r.get("prediction"))]
        return {"findings": [{"kind": "misclassified", "n": len(wrong), "examples": wrong[:20]}],
                "blocked": [], "note": "image-level diagnostic; no text cause assignment"}


class MarkdownReportPlugin(ReportPlugin):
    manifest = _manifest(
        "markdown_report", "report", "1.0.0",
        {"input": {"records": "object"}, "output": {"markdown": "string"}},
        {"formats": ["md"], "deterministic": True},
        ["write_run_dir"], ["test_p9_plugins.py::P9PluginTest.test_report_contract"],
        provenance="wraps agent.report.write_report")

    def render(self, records, out_path=None):
        lines = ["# YueJian Evaluation Agent Report", "",
                 "```json", json.dumps(records or {}, ensure_ascii=False, indent=2)[:4000], "```", ""]
        text = "\n".join(lines)
        if out_path:
            with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        return text


def register_builtins(registry):
    plugins = [
        RelationTaskPlugin(), CompareTaskPlugin(), DatasetAdapterPlugin(),
        PrecomputedModelPlugin(), ClassificationMetricPlugin(), CharSpanMetricPlugin(),
        ImageClassificationMetricPlugin(), AnomalyDetectionMetricPlugin(),
        PointCloudRegistrationMetricPlugin(), TextRelationDiagnosticPlugin(),
        ImageDiagnosticPlugin(), MarkdownReportPlugin(),
    ]
    for plugin in plugins:
        registry.register(plugin)
    return registry
