# -*- coding: utf-8 -*-
"""P14 user workspace: imported datasets, local models and prediction files.

The workspace is deliberately independent from the legacy ``YJ_AGENT_CONFIG``
file.  Existing aliases are still merged read-only by the Studio bootstrap; new
imports are copied into a user-owned workspace so the source file is never
modified.  No credentials are stored here.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time

from .contracts import AgentError

MAX_IMPORT_BYTES = 200 * 1024 * 1024
ALLOWED_EXT = (".jsonl", ".json", ".csv")


def workspace_root(cfg=None):
    explicit = os.environ.get("YJ_WORKSPACE")
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    if cfg and cfg.get("workspace_root"):
        value = str(cfg.get("workspace_root"))
        if os.path.isabs(value):
            return os.path.normpath(os.path.expanduser(value))
    return os.path.join(os.path.expanduser("~"), ".yuejian_eval")


def ensure_workspace(cfg=None):
    root = workspace_root(cfg)
    for name in ("datasets", "models", "predictions", "runs", "reviews", "versions", "imports"):
        os.makedirs(os.path.join(root, name), exist_ok=True)
    return root


def _path(root, name):
    return os.path.join(root, name + ".json")


def _load(path):
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8-sig") as fh:
            obj = json.load(fh)
        return obj if isinstance(obj, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_alias(value, field="alias"):
    alias = str(value or "").strip().lower()
    if not alias:
        raise AgentError("%s must not be empty" % field)
    allowed = set("abcdefghijklmnopqrstuvwxyz0123456789_-.")
    if any((ch not in allowed and not ("\u4e00" <= ch <= "\u9fff")) for ch in alias):
        raise AgentError("%s may only contain letters, numbers, _ - ." % field)
    return alias[:80]


def _safe_filename(name):
    base = os.path.basename(str(name or "import.jsonl"))
    cleaned = "".join(ch for ch in base if ch.isalnum() or ch in "._-")
    return cleaned[:100] or "import.jsonl"


def _read_rows(path, limit=None):
    rows = []
    lower = str(path).lower()
    if lower.endswith(".csv"):
        import csv
        with open(path, encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                rows.append(dict(row))
                if limit and len(rows) >= limit:
                    break
        return rows
    with open(path, encoding="utf-8-sig") as fh:
        if lower.endswith(".json"):
            data = json.load(fh)
            if isinstance(data, dict):
                data = data.get("rows") or data.get("data") or data.get("predictions")
            if not isinstance(data, list):
                raise AgentError("JSON file must contain an array or rows/data array")
            rows = data[:limit] if limit else data
        else:
            for line in fh:
                if not line.strip():
                    continue
                rows.append(json.loads(line))
                if limit and len(rows) >= limit:
                    break
    return rows


def _profile_rows(rows):
    fields = sorted({str(k) for row in rows if isinstance(row, dict) for k in row.keys()})
    sample = next((r for r in rows if isinstance(r, dict)), {})
    role_candidates = {
        "id": ("id", "uid", "row_id", "sample_id"),
        "answer": ("answer", "response", "output"),
        "claim": ("claim", "statement", "query"),
        "reference": ("reference", "gold_answer"),
        "evidence": ("evidence", "context", "passage", "documents"),
        "label": ("gold", "label", "relation", "verdict"),
        "source": ("source", "source_id", "url", "family", "group_id"),
    }
    roles = {}
    for role, candidates in role_candidates.items():
        for key in candidates:
            if key in sample:
                roles[role] = key
                break
    return {"fields": fields, "roles": roles, "n_sample": len(sample)}


def _count_rows(path):
    lower = str(path).lower()
    if lower.endswith(".json"):
        return len(_read_rows(path))
    if lower.endswith(".csv"):
        return len(_read_rows(path))
    n = 0
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                n += 1
    return n


def _copy_import(root, data, filename):
    if data is None:
        raise AgentError("file content is required")
    if len(data) > MAX_IMPORT_BYTES:
        raise AgentError("IMPORT_TOO_LARGE: file exceeds %d bytes" % MAX_IMPORT_BYTES)
    filename = _safe_filename(filename)
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXT:
        raise AgentError("UNSUPPORTED_FORMAT: expected .jsonl, .json or .csv")
    folder = os.path.join(root, "imports")
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, time.strftime("%Y%m%d-%H%M%S") + "-" + filename)
    with open(target, "wb") as fh:
        fh.write(data)
    return target


def register_dataset(alias, source_path=None, data=None, filename=None, cfg=None, note=""):
    root = ensure_workspace(cfg)
    alias = safe_alias(alias, "dataset alias")
    if source_path:
        source_path = os.path.abspath(os.path.expanduser(str(source_path)))
        if not os.path.isfile(source_path):
            raise AgentError("dataset file not found: %s" % source_path)
        if os.path.getsize(source_path) > MAX_IMPORT_BYTES:
            raise AgentError("IMPORT_TOO_LARGE: file exceeds %d bytes" % MAX_IMPORT_BYTES)
        if os.path.splitext(source_path)[1].lower() not in ALLOWED_EXT:
            raise AgentError("UNSUPPORTED_FORMAT: expected .jsonl, .json or .csv")
        folder = os.path.join(root, "datasets")
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, time.strftime("%Y%m%d-%H%M%S") + "-" + _safe_filename(os.path.basename(source_path)))
        shutil.copy2(source_path, target)
    else:
        target = _copy_import(root, data, filename or (alias + ".jsonl"))
    try:
        rows = _read_rows(target, limit=200)
        n_rows = _count_rows(target)
        profile = _profile_rows(rows)
    except (OSError, ValueError) as exc:
        raise AgentError("DATASET_INVALID: %s" % exc)
    item = {
        "alias": alias, "path": target, "source_path": os.path.abspath(source_path) if source_path else None,
        "sha256": _sha256_file(target), "n_rows": n_rows, "fields": profile["fields"],
        "roles": profile["roles"], "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "read_only_source": True, "note": str(note or ""),
    }
    data_store = _load(_path(root, "datasets"))
    data_store[alias] = item
    _save(_path(root, "datasets"), data_store)
    return item


def register_model(alias, path, task="text_classification", family="local_hf", cfg=None, note=""):
    root = ensure_workspace(cfg)
    alias = safe_alias(alias, "model alias")
    path = os.path.abspath(os.path.expanduser(str(path or "")))
    if not os.path.exists(path):
        raise AgentError("MODEL_NOT_FOUND: %s" % path)
    meta = {"alias": alias, "path": path, "task": task, "family": family, "note": str(note or ""),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if os.path.isdir(path):
        config_path = os.path.join(path, "config.json")
        if not os.path.isfile(config_path):
            raise AgentError("MODEL_INVALID: config.json is missing in model directory")
        try:
            with open(config_path, encoding="utf-8-sig") as fh:
                config = json.load(fh)
        except (OSError, ValueError) as exc:
            raise AgentError("MODEL_INVALID: cannot read config.json: %s" % exc)
        id2label = config.get("id2label") or {}
        labels = [id2label.get(str(i), id2label.get(i)) for i in range(len(id2label))] if isinstance(id2label, dict) else []
        weights = [n for n in os.listdir(path) if n.endswith((".safetensors", ".bin", ".ckpt", ".pt", ".pth"))]
        tokenizer = [n for n in ("tokenizer.json", "tokenizer_config.json", "vocab.txt", "sentencepiece.bpe.model")
                     if os.path.isfile(os.path.join(path, n))]
        if not weights:
            raise AgentError("MODEL_INVALID: no weight file in model directory")
        meta.update({"kind": "local_hf", "labels": labels, "weights": weights,
                     "tokenizer_files": tokenizer, "trust_remote_code": False})
    elif os.path.isfile(path):
        if os.path.splitext(path)[1].lower() not in ALLOWED_EXT:
            raise AgentError("UNSUPPORTED_FORMAT: predictions must be .jsonl/.json/.csv")
        rows = _read_rows(path, limit=3)
        if not rows:
            raise AgentError("MODEL_INVALID: predictions file is empty")
        meta.update({"kind": "predictions", "fields": _profile_rows(rows)["fields"],
                     "n_sample": len(rows)})
    else:
        raise AgentError("MODEL_NOT_FOUND: %s" % path)
    store = _load(_path(root, "models"))
    store[alias] = meta
    _save(_path(root, "models"), store)
    return meta


def register_predictions(alias, dataset_alias, source_path=None, data=None, filename=None, cfg=None, model_name=None):
    root = ensure_workspace(cfg)
    alias = safe_alias(alias, "prediction alias")
    ds = get_dataset(dataset_alias, cfg)
    if not ds:
        raise AgentError("DATASET_NOT_FOUND: %s" % dataset_alias)
    if source_path:
        source_path = os.path.abspath(os.path.expanduser(str(source_path)))
        if not os.path.isfile(source_path):
            raise AgentError("predictions file not found: %s" % source_path)
        with open(source_path, "rb") as fh:
            data = fh.read()
        filename = os.path.basename(source_path)
    target = _copy_import(root, data, filename or (alias + ".jsonl"))
    rows = _read_rows(target)
    if not rows:
        raise AgentError("PREDICTIONS_INVALID: file is empty")
    ids = [str(r.get("id")) for r in rows if isinstance(r, dict) and r.get("id") is not None]
    ds_rows = _read_rows(ds["path"])
    ds_ids = {str(r.get("id")) for r in ds_rows if isinstance(r, dict) and r.get("id") is not None}
    from . import eval_alignment
    alignment = eval_alignment.align_predictions(ds_rows, rows)
    overlap = alignment.get("matched_rows", 0)
    orders = []
    for row in rows:
        order = row.get("order") or row.get("labels") if isinstance(row, dict) else None
        if isinstance(order, dict):
            order = [order.get(str(i), order.get(i)) for i in range(len(order))]
        if isinstance(order, (list, tuple)) and order:
            normalized = [str(x) for x in order]
            if normalized not in orders:
                orders.append(normalized)
        elif isinstance(row.get("probs") or row.get("probabilities"), dict):
            normalized = [str(x) for x in (row.get("probs") or row.get("probabilities")).keys()]
            if normalized not in orders:
                orders.append(normalized)
    label_order = orders[0] if len(orders) == 1 else None
    item = {"alias": alias, "dataset": dataset_alias, "path": target,
            "sha256": _sha256_file(target), "n_rows": len(rows), "n_ids": len(set(ids)),
            "n_dataset_rows": len(ds_rows), "n_dataset_ids": len(ds_ids),
            "label_order": label_order,
            "label_order_source": "prediction_row_order" if label_order else None,
            "label_mapping": {"source_order": label_order,
                              "canonical_order": ["supports", "refutes", "insufficient"]} if label_order else None,
            "duplicate_dataset_ids": alignment.get("dataset_duplicate_ids") or {},
            "duplicate_prediction_ids": alignment.get("prediction_duplicate_ids") or {},
            "n_overlap": overlap,
            "coverage": round(overlap / len(ds_rows), 6) if ds_rows else None,
            "coverage_type": "row_level",
            "alignment_status": alignment.get("alignment_status"),
            "trustworthy_pairing": alignment.get("trustworthy_pairing"),
            "model_name": str(model_name or alias),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "read_only_source": True}
    store = _load(_path(root, "predictions"))
    store[alias] = item
    _save(_path(root, "predictions"), store)
    return item


def get_dataset(alias_or_path, cfg=None):
    root = ensure_workspace(cfg)
    value = str(alias_or_path or "")
    store = _load(_path(root, "datasets"))
    if value in store:
        return store[value]
    if os.path.isfile(value):
        return {"alias": os.path.splitext(os.path.basename(value))[0], "path": os.path.abspath(value)}
    return None


def get_model(alias, cfg=None):
    root = ensure_workspace(cfg)
    return _load(_path(root, "models")).get(str(alias or ""))


def get_predictions(alias, cfg=None):
    root = ensure_workspace(cfg)
    return _load(_path(root, "predictions")).get(str(alias or ""))


def list_datasets(cfg=None):
    root = ensure_workspace(cfg)
    return list(_load(_path(root, "datasets")).values())


def list_models(cfg=None):
    root = ensure_workspace(cfg)
    return list(_load(_path(root, "models")).values())


def list_predictions(cfg=None):
    root = ensure_workspace(cfg)
    return list(_load(_path(root, "predictions")).values())


def workspace_info(cfg=None):
    root = ensure_workspace(cfg)
    return {"root": root, "datasets": list_datasets(cfg), "models": list_models(cfg),
            "predictions": list_predictions(cfg)}


def runs_root(cfg=None):
    from .config import load_config
    cfg = cfg or load_config()
    root = ensure_workspace(cfg)
    return os.path.join(root, "runs")


def review_root(cfg=None):
    return os.path.join(ensure_workspace(cfg), "reviews")


def versions_root(cfg=None):
    return os.path.join(ensure_workspace(cfg), "versions")
