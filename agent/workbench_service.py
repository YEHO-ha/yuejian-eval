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
    ds_rows = _read_rows(dataset_path)
    ds_by_id = {str(r.get("id")): r for r in ds_rows if isinstance(r, dict) and r.get("id") is not None}
    rows = _read_rows(path)
    out = []
    missing = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        rid = row.get("id")
        if rid is None:
            continue
        key = str(rid)
        if key not in ds_by_id:
            missing.append(key)
            continue
        ds = ds_by_id[key]
        gold = ds.get("gold", ds.get("label", ds.get("relation")))
        pred = row.get("prediction", row.get("pred", row.get("label")))
        if pred is None and row.get("spans"):
            pred = 1
        item = {"id": rid, "gold": gold, "prediction": pred}
        for k in ("confidence", "conf", "score", "margin", "probs", "probabilities"):
            if k in row:
                item[k] = row[k]
        out.append(item)
    return out, missing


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
    if not rows:
        raise AgentError("PREDICTIONS_INVALID: no row matched the dataset ids")
    root = out_dir or p14_workspace.runs_root(cfg)
    name = "import-" + time.strftime("%Y%m%d-%H%M%S") + "-" + hashlib.sha256(
        (alias + str(time.time_ns())).encode()).hexdigest()[:6]
    target = os.path.join(root, name)
    os.makedirs(target, exist_ok=False)
    pred_path = os.path.join(target, "predictions.jsonl")
    with open(pred_path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    from .generic_eval import _classification_metrics
    pairs = [(r.get("gold"), r.get("prediction")) for r in rows]
    metrics = _classification_metrics(pairs)
    record = {
        "run_id": name, "task": "external_predictions", "kind": "classification",
        "status": "completed", "dataset": ds["path"], "dataset_sha256": ds["sha256"],
        "adapter": "external_predictions", "model": {"name": model_name or pred.get("model_name") or alias},
        "n_rows": len(rows), "metrics": metrics, "predictions": pred_path,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "missing_ids": missing[:100], "n_missing_ids": len(missing),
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
