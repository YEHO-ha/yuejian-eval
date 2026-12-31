# -*- coding: utf-8 -*-
"""P15 optional YueJian specialty plugin configuration.

The plugin is explicitly optional and disabled by default.  Configuration is
resolved from ``YJ_YUEJIAN_CONFIG`` or ``<YJ_WORKSPACE>/yuejian_specialty.json``;
no server path is baked into the package.
"""
from __future__ import annotations

import json
import os

from .contracts import AgentError

DEFAULT_STAGES = {
    "claim_extractor": {"type": "rule", "status": "RULE_FALLBACK"},
    "qualifier": {"type": "rule", "status": "RULE_FALLBACK"},
    "evidence_selector": {"type": "heuristic", "status": "HEURISTIC"},
    "relation_verifier": {"type": "hf_local", "status": "NOT_CONFIGURED", "path": ""},
    "doubt_localizer": {"type": "rule", "status": "RULE_FALLBACK"},
}


def config_path():
    explicit = os.environ.get("YJ_YUEJIAN_CONFIG")
    if explicit:
        return os.path.abspath(explicit)
    root = os.environ.get("YJ_WORKSPACE") or os.path.join(os.getcwd(), ".yuejian_workspace")
    return os.path.join(os.path.abspath(root), "yuejian_specialty.json")


def default_config():
    return {
        "schema": "yuejian.specialty.config.v1",
        "enabled": False,
        "version": "1.0.0b3",
        "stages": json.loads(json.dumps(DEFAULT_STAGES)),
        "limitations": ["optional and disabled by default", "no network", "no arbitrary code"],
    }


def load_config():
    path = config_path()
    base = default_config()
    if not os.path.isfile(path):
        base["config_path"] = path
        return base
    try:
        with open(path, encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise AgentError("YUEJIAN_CONFIG_INVALID: %s" % exc)
    if not isinstance(data, dict):
        raise AgentError("YUEJIAN_CONFIG_INVALID: root must be an object")
    for key, value in data.items():
        if key == "stages" and isinstance(value, dict):
            for stage, stage_cfg in value.items():
                if isinstance(stage_cfg, dict):
                    merged = dict(base["stages"].get(stage) or {})
                    merged.update(stage_cfg)
                    base["stages"][stage] = merged
        else:
            base[key] = value
    base["config_path"] = path
    return base


def save_config(cfg):
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    return path
