# -*- coding: utf-8 -*-
"""Allow-listed local model aliases for the Evaluation Agent.

This registry points at REAL server artifacts discovered on 2026-12-29.
It never downloads, trains, or mutates a model.
"""
from __future__ import annotations

import os

from .contracts import AgentError

DEFAULT_MODELS = {
    "g25": {
        "path": "/data/audio/yehaochuan/v84work/g25s4500_s17",
        "task": "relation_eval",
        "family": "g25",
        "note": "current relation baseline",
    },
    "g330": {
        "path": "/data/audio/yehaochuan/v84work/g330_45_s17",
        "task": "relation_eval",
        "family": "g330",
        "note": "strongest relation candidate; not yet promoted",
    },
    "h0": {
        "path": "/data/audio/yehaochuan/v84work/l01_tok_reload_h0mmbert",
        "task": "span_eval",
        "family": "H0",
        "note": "English token-span reference",
    },
    "l24": {
        "path": "/data/audio/yehaochuan/v84work/l24_hf",
        "task": "span_eval",
        "family": "L24",
        "note": "exported L24 HF token-span reference; English",
    },
}

ALLOWED_ROOTS = (
    "/data/audio/yehaochuan/v84work",
    "/data/audio/yehaochuan/TTS-TraceBench/pretrained",
)


def _extra_models():
    """Optional environment aliases: YJ_AGENT_MODEL_<NAME>=/absolute/path."""
    out = {}
    prefix = "YJ_AGENT_MODEL_"
    for key, value in os.environ.items():
        if key.upper().startswith(prefix) and value:
            out[key[len(prefix):].lower()] = {"path": value, "task": None, "family": key}
    return out


def registry():
    out = {k: dict(v) for k, v in DEFAULT_MODELS.items()}
    out.update(_extra_models())
    return out


def _is_allowed(path):
    if not os.path.isabs(path):
        return False
    norm = os.path.normpath(path)
    for root in ALLOWED_ROOTS:
        try:
            if os.path.commonpath([norm, os.path.normpath(root)]) == os.path.normpath(root):
                return True
        except ValueError:
            continue
    # development/test override for an explicit workspace fixture
    extra = os.environ.get("YJ_AGENT_ALLOWED_ROOT")
    if extra:
        try:
            return os.path.commonpath([norm, os.path.normpath(extra)]) == os.path.normpath(extra)
        except ValueError:
            return False
    return False


def resolve_model(ref):
    """Resolve an alias or an absolute path inside an allowed root."""
    ref = str(ref or "").strip()
    if not ref:
        raise AgentError("empty model reference")
    reg = registry()
    key = ref.lower()
    if key in reg:
        item = dict(reg[key])
        item["alias"] = key
        return item
    if not _is_allowed(ref):
        raise AgentError("model path is not under an approved root: %s" % ref)
    return {"path": ref, "task": None, "family": os.path.basename(os.path.dirname(ref)) or "custom", "alias": None}


def list_models():
    return registry()
