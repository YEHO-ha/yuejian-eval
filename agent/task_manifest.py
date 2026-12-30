# -*- coding: utf-8 -*-
"""Unified task manifest for text, image and point-cloud imports (P11-2).

A manifest is declarative: it records where real inputs live and which fields
are required.  It never invents missing columns or converts synthetic fixtures
into real evidence.  Existing task readers remain the source of truth.
"""
from __future__ import annotations

import json
import os

from .contracts import AgentError

SCHEMA = "yuejian.task_manifest.v1"
KINDS = ("text_classification", "nli", "image_anomaly", "pointcloud_registration")
REQUIRED = ("schema", "kind", "inputs")


def _resolve(path, base):
    if path is None:
        return None
    if isinstance(path, list):
        return [_resolve(x, base) for x in path]
    path = os.path.expanduser(str(path))
    return path if os.path.isabs(path) else os.path.abspath(os.path.join(base, path))


def validate_manifest(data, check_paths=True, base_dir=None):
    if not isinstance(data, dict):
        raise AgentError("task manifest must be an object")
    missing = [k for k in REQUIRED if data.get(k) in (None, "", [], {})]
    if missing:
        raise AgentError("task manifest missing: %s" % ", ".join(missing))
    if data.get("schema") != SCHEMA:
        raise AgentError("unsupported task manifest schema: %s" % data.get("schema"))
    if data.get("kind") not in KINDS:
        raise AgentError("unsupported task kind: %s" % data.get("kind"))
    inputs = data.get("inputs")
    if not isinstance(inputs, dict):
        raise AgentError("task manifest inputs must be an object")
    base = os.path.abspath(base_dir or os.getcwd())
    resolved = dict(data)
    resolved["inputs"] = {k: _resolve(v, base) for k, v in inputs.items()}
    if "fields" in data and not isinstance(data["fields"], dict):
        raise AgentError("task manifest fields must be an object")
    if check_paths:
        for key, value in resolved["inputs"].items():
            values = value if isinstance(value, list) else [value]
            for path in values:
                if path and str(path).lower().endswith((".jsonl", ".json", ".csv", ".tsv", ".pcd", ".ply", ".png", ".jpg", ".jpeg")):
                    if not os.path.exists(path):
                        raise AgentError("INPUT_NOT_FOUND: %s (%s)" % (path, key))
    return resolved


def load_manifest(path, check_paths=True):
    if not os.path.isfile(path):
        raise AgentError("task manifest not found: %s" % path)
    with open(path, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    return validate_manifest(data, check_paths=check_paths, base_dir=os.path.dirname(os.path.abspath(path)))


def manifest_template(kind):
    if kind not in KINDS:
        raise AgentError("unsupported task kind: %s" % kind)
    return {"schema": SCHEMA, "kind": kind, "inputs": {}, "fields": {},
            "protocol": {}, "note": "fill real paths; no synthetic substitution"}
