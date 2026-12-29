# -*- coding: utf-8 -*-
"""Safe local configuration updates for the UI (no secrets, atomic writes)."""
from __future__ import annotations

import json
import os
import tempfile

from .config import CONFIG_ENV, CONFIG_FILENAME, load_config
from .contracts import AgentError


def _config_file():
    return os.environ.get(CONFIG_ENV) or os.path.join(os.path.dirname(__file__), CONFIG_FILENAME)


def _within(path, roots):
    p = os.path.normcase(os.path.realpath(path))
    for root in roots or []:
        r = os.path.normcase(os.path.realpath(root))
        try:
            if os.path.commonpath([p, r]) == r:
                return True
        except ValueError:
            pass
    return False


def _safe_path(value, roots, field):
    path = os.path.abspath(os.path.expanduser(str(value or "")))
    if not os.path.isfile(path):
        raise AgentError("%s is not an existing file" % field)
    if roots and not _within(path, roots):
        raise AgentError("%s is outside configured roots" % field)
    return path


def save_dataset(alias, path, cfg=None):
    cfg = cfg or load_config()
    alias = str(alias or "").strip().lower()
    if not alias or not alias.replace("_", "").replace("-", "").isalnum():
        raise AgentError("dataset alias must be simple letters/numbers/_/-")
    safe = _safe_path(path, cfg.get("data_roots") or [], "dataset")
    current = dict(cfg.get("datasets") or {})
    current[alias] = safe
    _write_config({"datasets": current})
    return {"alias": alias, "path": safe}


def save_model(alias, path, task, cfg=None):
    cfg = cfg or load_config()
    alias = str(alias or "").strip().lower()
    if not alias or not alias.replace("_", "").replace("-", "").isalnum():
        raise AgentError("model alias must be simple letters/numbers/_/-")
    safe = _safe_path(path, cfg.get("allowed_roots") or [], "model")
    if task not in ("relation_eval", "span_eval"):
        raise AgentError("model task must be relation_eval or span_eval")
    current = dict(cfg.get("models") or {})
    current[alias] = {"path": safe, "task": task, "family": "ui-added",
                      "authorization": {"approved": True, "scope": "local_evaluation"}}
    _write_config({"models": current})
    return {"alias": alias, "path": safe, "task": task}


def _write_config(patch):
    path = _config_file()
    if not path or not os.path.isfile(path):
        raise AgentError("local config is not initialized; set YJ_AGENT_CONFIG first")
    with open(path, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    data.update(patch)
    fd, tmp = tempfile.mkstemp(prefix="yj_config_", suffix=".json", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
