# -*- coding: utf-8 -*-
"""Local-only configuration for the Evaluation Agent.

No server paths, model directories, dataset aliases, or authorization grants are
hard-coded in the public source tree.  They come from a local JSON file pointed to
by ``YJ_AGENT_CONFIG`` (or ``agent/local_config.json``, which is git-ignored), or
from a private deployment repository.
"""
from __future__ import annotations

import json
import os

from .contracts import AgentError

CONFIG_ENV = "YJ_AGENT_CONFIG"
CONFIG_FILENAME = "local_config.json"
DEFAULT_RUNS_DIRNAME = ".yuejian_agent/runs"


def _default_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), CONFIG_FILENAME)


def _explicit_path(path=None):
    if path:
        return path
    return os.environ.get(CONFIG_ENV)


def _abs_path(value, field):
    value = os.path.expanduser(str(value or "").strip())
    if not value:
        raise AgentError("config field %s must not be empty" % field)
    if not os.path.isabs(value):
        raise AgentError("config field %s must be an absolute path: %s" % (field, value))
    return os.path.normpath(value)


def _dict(value, field):
    if not isinstance(value, dict):
        raise AgentError("config field %s must be an object" % field)
    return value


def _list_of_paths(value, field):
    if value is None:
        return []
    if not isinstance(value, list):
        raise AgentError("config field %s must be a list" % field)
    return [_abs_path(x, field) for x in value]


def default_config():
    return {
        "models": {},
        "datasets": {},
        "allowed_roots": [],
        "data_roots": [],
        "runs_root": os.path.join(os.path.expanduser("~"), DEFAULT_RUNS_DIRNAME),
    }


def load_config(path=None):
    """Load and validate a local config.

    A missing explicit/env config is an error.  A missing default file simply
    means no model/model aliases are configured, which keeps the source tree
    importable without exposing private paths.
    """
    explicit = _explicit_path(path)
    config_path = explicit or _default_path()
    if not os.path.isfile(config_path):
        if explicit:
            raise AgentError("agent config not found: %s" % config_path)
        cfg = default_config()
        cfg["_source"] = None
        return cfg

    try:
        with open(config_path, encoding="utf-8-sig") as fh:
            raw = json.load(fh)
    except (OSError, ValueError) as exc:
        raise AgentError("cannot read agent config %s: %s" % (config_path, exc))
    if not isinstance(raw, dict):
        raise AgentError("agent config root must be an object")

    cfg = default_config()
    cfg.update(raw)
    cfg["_source"] = os.path.abspath(config_path)
    cfg["models"] = _dict(cfg.get("models") or {}, "models")
    cfg["datasets"] = _dict(cfg.get("datasets") or {}, "datasets")
    cfg["allowed_roots"] = _list_of_paths(cfg.get("allowed_roots"), "allowed_roots")
    cfg["data_roots"] = _list_of_paths(cfg.get("data_roots"), "data_roots")
    cfg["runs_root"] = _abs_path(cfg.get("runs_root") or default_config()["runs_root"], "runs_root")

    for alias, item in cfg["models"].items():
        if not isinstance(item, dict):
            raise AgentError("model %s must be an object" % alias)
        item["path"] = _abs_path(item.get("path"), "models.%s.path" % alias)
        task = item.get("task")
        if task not in (None, "relation_eval", "span_eval"):
            raise AgentError("model %s has unsupported task %r" % (alias, task))
        auth = item.get("authorization")
        if auth is not None and not isinstance(auth, (dict, bool)):
            raise AgentError("model %s authorization must be an object or boolean" % alias)
        weights = item.get("weights")
        if weights is not None and not isinstance(weights, (dict, list)):
            raise AgentError("model %s weights must be an object or list" % alias)

    for alias, data_path in cfg["datasets"].items():
        cfg["datasets"][alias] = _abs_path(data_path, "datasets.%s" % alias)
    return cfg


def model_aliases(cfg=None):
    return sorted((cfg or load_config()).get("models", {}).keys())


def dataset_aliases(cfg=None):
    return dict((cfg or load_config()).get("datasets", {}))
