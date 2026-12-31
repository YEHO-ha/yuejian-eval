# -*- coding: utf-8 -*-
"""P13-03: persistent, explicit plugin enable/disable state.

Nothing in this module imports plugin code.  Disabled plugins are never loaded.
"""
from __future__ import annotations

import json
import os
import threading

_LOCK = threading.Lock()


def state_path(config_dir=None):
    root = config_dir or os.environ.get("YJ_PLUGIN_STATE_DIR") or os.path.join(
        os.path.expanduser("~"), ".yuejian")
    return os.path.join(root, "plugins.json")


def load_state(config_dir=None):
    path = state_path(config_dir)
    if not os.path.isfile(path):
        return {"schema": "yuejian.plugin_state.v1", "enabled": []}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("schema", "yuejian.plugin_state.v1")
        data.setdefault("enabled", [])
        return data
    except (OSError, ValueError):
        return {"schema": "yuejian.plugin_state.v1", "enabled": []}


def is_enabled(plugin_id, config_dir=None):
    return plugin_id in (load_state(config_dir).get("enabled") or [])


def set_enabled(plugin_id, enabled, config_dir=None):
    path = state_path(config_dir)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with _LOCK:
        data = load_state(config_dir)
        values = set(data.get("enabled") or [])
        if enabled:
            values.add(plugin_id)
        else:
            values.discard(plugin_id)
        data["enabled"] = sorted(values)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return data
