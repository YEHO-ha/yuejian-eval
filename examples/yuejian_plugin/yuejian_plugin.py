# -*- coding: utf-8 -*-
"""Optional YueJian specialty plugin.

This file uses only the public ``yuejian_eval`` package when it is callable.
It never hardcodes the research repository, server paths, account names or
weights.  Without explicit environment configuration it reports
``NOT_CONFIGURED`` instead of guessing.
"""
from __future__ import annotations

import json
import os

PLUGIN_ID = "yuejian-specialty"
PLUGIN_VERSION = "1.0.0b1"


def _manifest_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "manifest.json")


def describe():
    with open(_manifest_path(), encoding="utf-8") as fh:
        return json.load(fh)


def configuration():
    return {
        "model_path": os.environ.get("YJ_YUEJIAN_MODEL_PATH"),
        "data_contract": os.environ.get("YJ_YUEJIAN_DATA_CONTRACT"),
        "label_map": os.environ.get("YJ_YUEJIAN_LABEL_MAP"),
    }


def health():
    cfg = configuration()
    missing = [k for k, v in cfg.items() if not v]
    if missing:
        return {"status": "NOT_CONFIGURED", "missing": missing,
                "message": "set the YJ_YUEJIAN_* variables explicitly; no internal defaults"}
    return {"status": "READY", "config_keys": sorted(cfg)}


def build_task_spec(dataset, model, task="relation_eval"):
    cfg = configuration()
    if not cfg["model_path"] or not cfg["data_contract"]:
        raise RuntimeError("plugin is NOT_CONFIGURED: YJ_YUEJIAN_MODEL_PATH and "
                           "YJ_YUEJIAN_DATA_CONTRACT are required")
    try:
        import yuejian_eval  # public package, optional
        version = getattr(yuejian_eval, "__version__", "unknown")
    except ImportError:
        raise RuntimeError("optional dependency yuejian-eval is not installed")
    return {"schema": "yuejian.plugin_task_spec.v1", "plugin": PLUGIN_ID,
            "plugin_version": PLUGIN_VERSION, "package_version": version,
            "task": task, "dataset": dataset, "model": model,
            "model_path": cfg["model_path"], "data_contract": cfg["data_contract"],
            "provenance": {"prediction_source": "real_model_prediction",
                           "verified": True}}


def diagnose(records):
    """Attach the public diagnosis vocabulary without importing internals."""
    out = []
    for row in records or []:
        item = dict(row)
        item.setdefault("provenance", {"schema": "yuejian.provenance.v1",
                                       "prediction_source": "unverified", "verified": False})
        out.append(item)
    return {"schema": "yuejian.plugin_diagnosis.v1", "n": len(out), "records": out}
