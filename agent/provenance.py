# -*- coding: utf-8 -*-
"""P13-03: prediction/label provenance vocabulary and normalization."""
from __future__ import annotations

PROVENANCE_SCHEMA = "yuejian.provenance.v1"
PREDICTION_SOURCES = ("real_model_prediction", "human_gold", "weak_label", "unverified")


def normalize(value):
    if isinstance(value, dict):
        source = value.get("prediction_source") or value.get("source") or "unverified"
        if source not in PREDICTION_SOURCES:
            source = "unverified"
        out = dict(value)
        out["schema"] = PROVENANCE_SCHEMA
        out["prediction_source"] = source
        out["verified"] = bool(value.get("verified", source in ("real_model_prediction", "human_gold")))
        return out
    source = value if isinstance(value, str) and value in PREDICTION_SOURCES else "unverified"
    return {"schema": PROVENANCE_SCHEMA, "prediction_source": source,
            "verified": source in ("real_model_prediction", "human_gold")}


def from_row(row, adapter=None, model_id=None, run_id=None, default="unverified"):
    raw = (row or {}).get("provenance") or (row or {}).get("prediction_source") or default
    out = normalize(raw)
    if adapter is not None and out["prediction_source"] == "unverified":
        # A local HF/precomputed adapter is still a model prediction only when
        # the caller explicitly declared it; never infer "real" from file type.
        if getattr(adapter, "uses_model", False) and getattr(adapter, "declared_real_model", False):
            out["prediction_source"] = "real_model_prediction"
            out["verified"] = True
    out["model_id"] = model_id or (row or {}).get("model_id")
    out["run_id"] = run_id or (row or {}).get("run_id")
    return out
