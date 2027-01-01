# -*- coding: utf-8 -*-
"""P14 workbench service: import resources -> run a real evaluation.

This module does not train or invent models.  It writes a temporary generic
evaluation config and calls the existing ``agent.generic_eval.run_task`` engine,
or materializes an imported prediction file into a real run directory so the
model diagnostics can compare it.
"""
from __future__ import annotations

import hashlib
import json
import os
import time

from .contracts import AgentError
from . import p14_workspace
from . import eval_alignment


def _read_rows(path):
    return p14_workspace._read_rows(path)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _field_roles(dataset):
    roles = dataset.get("roles") or {}
    fields = {
        "id": roles.get("id") or "id",
        "text": roles.get("claim") or roles.get("answer") or "claim",
        "label": roles.get("label") or "gold",
        "context": roles.get("evidence") or "evidence",
        "spans": "gold_spans",
    }
    return fields


def _normalize_predictions(path, dataset_path):
    """Align predictions to the full dataset with explicit failure buckets.

    Returns ``(rows, alignment)`` where ``rows`` are the dataset rows that have
    a matched prediction and ``alignment`` contains total/missing/ambiguous
    counts.  Duplicate ids never overwrite one another.
    """
    ds_rows = _read_rows(dataset_path)
    pred_rows = _read_rows(path)
    alignment = eval_alignment.align_predictions(ds_rows, pred_rows)
    out = []
    for item in alignment.get("rows") or []:
        pred_row = item.get("prediction_row")
        if not pred_row or item.get("prediction_status") != "matched":
            continue
        pred = pred_row.get("prediction", pred_row.get("pred", pred_row.get("label")))
        probs = pred_row.get("probs", pred_row.get("probabilities"))
        if pred is None and isinstance(probs, dict) and probs:
            pred = max(probs.items(), key=lambda kv: float(kv[1] or 0.0))[0]
        if pred is None and isinstance(probs, (list, tuple)) and probs:
            order = pred_row.get("order") or pred_row.get("labels") or []
            idx = max(range(len(probs)), key=lambda i: float(probs[i] or 0.0))
            pred = order[idx] if idx < len(order) else idx
        if pred is None and pred_row.get("spans"):
            pred = 1
        if pred is not None and isinstance(pred_row, dict) and pred_row.get("prediction") is None:
            pred_row["prediction"] = pred
        row = {
            "id": item.get("_original_id"),
            "row_key": item.get("_row_key"),
            "row_index": item.get("_row_index"),
            "gold": item.get("gold", item.get("label", item.get("relation"))),
            "prediction": pred,
        }
        for key in ("confidence", "conf", "score", "margin", "probs", "probabilities", "order", "labels"):
            if key in pred_row:
                row[key] = pred_row[key]
        out.append(row)
    return out, alignment


def _label_order_from_rows(rows):
    """Return a stable source label order when prediction rows declare one."""
    seen = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        order = row.get("order") or row.get("labels")
        if isinstance(order, dict):
            order = [order.get(str(i), order.get(i)) for i in range(len(order))]
        if isinstance(order, (list, tuple)) and order:
            normalized = [str(x) for x in order]
            if normalized not in seen:
                seen.append(normalized)
        elif isinstance(row.get("probs") or row.get("probabilities"), dict):
            normalized = [str(x) for x in (row.get("probs") or row.get("probabilities")).keys()]
            if normalized not in seen:
                seen.append(normalized)
    if len(seen) == 1:
        return seen[0], "prediction_row_order"
    if len(seen) > 1:
        return seen[0], "prediction_row_order_inconsistent"
    return None, None


def create_prediction_run(alias, dataset_alias=None, model_name=None, cfg=None, out_dir=None):
    """Materialize an imported prediction file as a real run directory."""
    cfg = cfg or __import__("agent.config", fromlist=["load_config"]).load_config()
    pred = p14_workspace.get_predictions(alias, cfg)
    if not pred:
        raise AgentError("PREDICTION_NOT_FOUND: %s" % alias)
    dataset_alias = dataset_alias or pred.get("dataset")
    ds = p14_workspace.get_dataset(dataset_alias, cfg)
    if not ds:
        raise AgentError("DATASET_NOT_FOUND: %s" % dataset_alias)
    rows, missing = _normalize_predictions(pred["path"], ds["path"])
    alignment = missing
    if not rows and not (alignment.get("dataset_total_rows") or 0):
        raise AgentError("PREDICTIONS_INVALID: dataset has no rows")
    root = out_dir or p14_workspace.runs_root(cfg)
    name = "import-" + time.strftime("%Y%m%d-%H%M%S") + "-" + hashlib.sha256(
        (alias + str(time.time_ns())).encode()).hexdigest()[:6]
    target = os.path.join(root, name)
    os.makedirs(target, exist_ok=False)
    pred_path = os.path.join(target, "predictions.jsonl")
    with open(pred_path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    from .eval_alignment import classification_metrics_v3
    from . import __version__ as app_version
    metrics = classification_metrics_v3(alignment)
    label_order, label_order_source = _label_order_from_rows(rows)
    alignment_path = os.path.join(target, "alignment.json")
    with open(alignment_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(alignment, fh, ensure_ascii=False, indent=2)
    record = {
        "run_id": name, "task": "external_predictions", "kind": "classification",
        "app_version": app_version,
        "status": "completed", "dataset": ds["path"], "dataset_sha256": ds["sha256"],
        "dataset_alias": dataset_alias, "prediction_alias": alias,
        "adapter": "external_predictions", "model": {"name": model_name or pred.get("model_name") or alias},
        "label_order": label_order, "label_order_source": label_order_source,
        "label_mapping": {"source_order": label_order,
                          "canonical_order": ["supports", "refutes", "insufficient"]} if label_order else None,
        "n_rows": alignment.get("dataset_total_rows", len(rows)),
        "n_matched_rows": len(rows), "metrics": metrics,
        "predictions": pred_path, "alignment": alignment_path,
        "trustworthy_pairing": metrics.get("trustworthy_pairing"),
        "suppressed_reason": None if metrics.get("trustworthy_pairing") else metrics.get("alignment_status"),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "missing_ids": alignment.get("missing_row_keys")[:100],
        "n_missing_ids": alignment.get("missing_prediction_rows", 0),
        "source_prediction": pred["path"], "source_sha256": pred.get("sha256"),
        "no_training": True, "network": False,
    }
    with open(os.path.join(target, "run.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(target, "metrics.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(metrics, fh, ensure_ascii=False, indent=2)
    return {"run_dir": target, "record": record}


def run_generic(dataset_alias, model_alias=None, prediction_alias=None,
                task="text_classification", kind="classification", fields=None,
                labels=None, cfg=None, out_dir=None):
    """Run the existing generic evaluation engine with imported resources."""
    from .config import load_config
    from .generic_eval import run_task
    cfg = cfg or load_config()
    ds = p14_workspace.get_dataset(dataset_alias, cfg)
    if not ds:
        raise AgentError("DATASET_NOT_FOUND: %s" % dataset_alias)
    fields = dict(_field_roles(ds), **(fields or {}))
    root = p14_workspace.runs_root(cfg)
    task_name = "p14_" + time.strftime("%Y%m%d-%H%M%S")
    config_path = os.path.join(root, "_configs", task_name + ".json")
    os.makedirs(os.path.dirname(config_path), exist_ok=True)
    spec = {
        "dataset": ds["path"], "kind": kind, "fields": fields,
        "labels": labels or {}, "protocol": {"source": "p14_workbench"},
    }
    if prediction_alias:
        pred = p14_workspace.get_predictions(prediction_alias, cfg)
        if not pred:
            raise AgentError("PREDICTION_NOT_FOUND: %s" % prediction_alias)
        spec["adapter"] = {"type": "precomputed", "predictions": pred["path"],
                           "name": pred.get("model_name") or prediction_alias}
        spec["model"] = {"name": pred.get("model_name") or prediction_alias}
    elif model_alias:
        model = p14_workspace.get_model(model_alias, cfg)
        if not model:
            raise AgentError("MODEL_NOT_FOUND: %s" % model_alias)
        if model.get("kind") == "predictions" or model.get("family") == "predictions":
            spec["adapter"] = {"type": "precomputed", "predictions": model["path"],
                               "name": model.get("alias") or model_alias}
            spec["model"] = {"name": model.get("alias") or model_alias}
        else:
            spec["adapter"] = {"type": "hf_local", "name": "hf_local",
                               "params": {"mode": "nli" if kind == "nli" else "text_classification"}}
            spec["model"] = {"name": model.get("alias") or model_alias, "path": model["path"]}
    else:
        raise AgentError("MODEL_OR_PREDICTION_REQUIRED")
    config = {"tasks": {task_name: spec}}
    with open(config_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(config, fh, ensure_ascii=False, indent=2)
    target = os.path.join(root, task_name)
    record = run_task(config_path, task_name, out_dir=target, confirm=True)
    return {"run_dir": target, "record": record, "config": config_path}


def run_imported_predictions(alias, dataset_alias=None, model_name=None, cfg=None):
    return create_prediction_run(alias, dataset_alias=dataset_alias, model_name=model_name, cfg=cfg)


def list_runs(cfg=None, limit=200):
    from .config import load_config
    cfg = cfg or load_config()
    roots = []
    try:
        roots.append(os.path.abspath(cfg.get("runs_root")))
    except Exception:
        pass
    roots.append(p14_workspace.runs_root(cfg))
    seen = set()
    out = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root), reverse=True):
            d = os.path.join(root, name)
            if d in seen or not os.path.isdir(d):
                continue
            seen.add(d)
            rp = os.path.join(d, "run.json")
            if not os.path.isfile(rp):
                continue
            try:
                with open(rp, encoding="utf-8-sig") as fh:
                    rec = json.load(fh)
            except (OSError, ValueError):
                continue
            out.append({"id": name, "run_dir": d, "run_id": rec.get("run_id") or name,
                        "task": rec.get("task"), "kind": rec.get("kind"),
                        "status": rec.get("status"), "model": rec.get("model"),
                        "dataset": rec.get("dataset"), "dataset_sha256": rec.get("dataset_sha256"),
                        "n_rows": rec.get("n_rows"), "metrics": rec.get("metrics") or {},
                        "started_at": rec.get("started_at")})
            if len(out) >= limit:
                return out
    return out


def find_run(run_id_or_dir, cfg=None):
    """Resolve a history id or absolute run directory to a run directory."""
    if not run_id_or_dir:
        raise AgentError("run id is required")
    value = os.path.abspath(os.path.expanduser(str(run_id_or_dir)))
    if os.path.isdir(value) and os.path.isfile(os.path.join(value, "run.json")):
        return value
    for item in list_runs(cfg=cfg, limit=2000):
        if item["id"] == str(run_id_or_dir) or item.get("run_id") == str(run_id_or_dir):
            return item["run_dir"]
    raise AgentError("run not found: %s" % run_id_or_dir)
