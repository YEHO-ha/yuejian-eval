# -*- coding: utf-8 -*-
"""Allow-listed model resolution and strict local validation.

Model aliases, paths, task types, weight digests, allowed roots and user
authorization all come from the local config (see :mod:`agent.config`).  The
registry itself contains no server paths and does not silently accept arbitrary
absolute paths: an explicit path must match a configured model entry.
"""
from __future__ import annotations

import hashlib
import os

from .config import load_config, model_aliases
from .contracts import AgentError


def _commonpath(path, roots):
    path = os.path.normcase(os.path.realpath(path))
    for root in roots:
        root = os.path.normcase(os.path.realpath(root))
        try:
            if os.path.commonpath([path, root]) == root:
                return True
        except ValueError:
            continue
    return False


def _authorized(entry):
    auth = entry.get("authorization")
    if auth is True:
        return True, {"approved": True}
    if not isinstance(auth, dict) or auth.get("approved") is not True:
        return False, auth
    scope = str(auth.get("scope") or "").strip()
    if not scope:
        return False, auth
    return True, auth


def _weight_items(entry):
    """Return [(relative_file, expected_sha256)] and require a real digest."""
    weights = entry.get("weights")
    if isinstance(weights, dict):
        items = list(weights.items())
    elif isinstance(weights, list):
        digest_map = entry.get("weight_sha256") or {}
        if not isinstance(digest_map, dict):
            raise AgentError("model %s weight_sha256 must be an object" % entry.get("path"))
        items = [(name, digest_map.get(name)) for name in weights]
    elif entry.get("weight_file") and entry.get("weight_sha256"):
        items = [(entry["weight_file"], entry["weight_sha256"])]
    else:
        raise AgentError("model %s has no configured weight digest" % (entry.get("path") or "?"))
    out = []
    for name, digest in items:
        if isinstance(digest, dict):
            digest = digest.get("sha256")
        digest = str(digest or "").strip().lower()
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise AgentError("model %s weight %s has no valid sha256 digest" % (entry.get("path"), name))
        rel = str(name or "").strip()
        if not rel or os.path.isabs(rel) or ".." in rel.replace("\\", "/").split("/"):
            raise AgentError("model weight path must be a safe relative path: %r" % name)
        out.append((rel, digest))
    if not out:
        raise AgentError("model %s has an empty weight list" % entry.get("path"))
    return out


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def registry(cfg=None):
    cfg = cfg or load_config()
    return dict((k, dict(v)) for k, v in cfg.get("models", {}).items())


def resolve_model(ref, cfg=None):
    """Resolve an alias, or an absolute path exactly matching a configured entry."""
    cfg = cfg or load_config()
    ref = str(ref or "").strip()
    if not ref:
        raise AgentError("empty model reference")
    models = cfg.get("models", {})
    key = ref.lower()
    if key in models:
        item = dict(models[key])
        item["alias"] = key
        return item
    if os.path.isabs(ref):
        target = os.path.normcase(os.path.realpath(ref))
        for alias, item in models.items():
            configured = os.path.normcase(os.path.realpath(item.get("path", "")))
            if configured == target:
                out = dict(item)
                out["alias"] = alias
                return out
    raise AgentError("model is not in the configured allow-list: %s" % ref)


def validate_model(ref, expected_task=None, cfg=None, check_weights=True):
    """Validate alias/path, real path, symlink target, task, weights and authorization."""
    cfg = cfg or load_config()
    entry = resolve_model(ref, cfg)
    configured_path = os.path.abspath(entry["path"])
    real_path = os.path.realpath(configured_path)
    is_symlink = os.path.islink(configured_path)

    if not os.path.isdir(real_path):
        raise AgentError("model directory does not exist: %s" % configured_path)
    roots = cfg.get("allowed_roots") or []
    if not roots:
        raise AgentError("no allowed_roots configured for model validation")
    if not _commonpath(real_path, roots):
        raise AgentError("model real path is outside allowed_roots: %s -> %s" % (configured_path, real_path))

    task = entry.get("task")
    if expected_task and task != expected_task:
        raise AgentError("model %s is configured for task %r, not %r" % (entry.get("alias") or ref, task, expected_task))

    approved, auth = _authorized(entry)
    if not approved:
        raise AgentError("model %s has no approved user authorization" % (entry.get("alias") or ref))

    weight_checks = []
    if check_weights:
        for rel, expected in _weight_items(entry):
            weight_path = os.path.realpath(os.path.join(real_path, rel))
            if os.path.commonpath([weight_path, real_path]) != real_path:
                raise AgentError("model weight escapes model directory: %s" % rel)
            if not os.path.isfile(weight_path):
                raise AgentError("model weight file missing: %s" % rel)
            actual = _sha256_file(weight_path)
            weight_checks.append({"file": rel, "sha256": actual, "expected": expected})
            if actual != expected:
                raise AgentError("model weight SHA mismatch for %s: %s != %s" % (rel, actual, expected))

    return {
        "alias": entry.get("alias"),
        "configured_path": configured_path,
        "path": real_path,
        "is_symlink": is_symlink,
        "task": task,
        "family": entry.get("family"),
        "authorization": auth,
        "weights": weight_checks,
    }


def validate_dataset(path, cfg=None):
    """Validate an existing regular dataset file and its allowed data root."""
    cfg = cfg or load_config()
    if not path:
        raise AgentError("dataset path is empty")
    if str(path) in (cfg.get("datasets") or {}):
        path = cfg["datasets"][str(path)]
    abs_path = os.path.abspath(os.path.expanduser(str(path)))
    real_path = os.path.realpath(abs_path)
    if not os.path.isfile(real_path):
        raise AgentError("dataset does not exist: %s" % abs_path)
    roots = cfg.get("data_roots") or []
    if roots and not _commonpath(real_path, roots):
        raise AgentError("dataset real path is outside data_roots: %s -> %s" % (abs_path, real_path))
    return {"configured_path": abs_path, "path": real_path, "is_symlink": os.path.islink(abs_path)}


def list_models(cfg=None):
    """Return configured model metadata without fabricating defaults."""
    cfg = cfg or load_config()
    out = {}
    for alias, item in cfg.get("models", {}).items():
        out[alias] = {k: item.get(k) for k in ("path", "task", "family", "note") if k in item}
        out[alias]["authorization"] = bool(_authorized(item)[0])
    return out


def configured_aliases(cfg=None):
    return model_aliases(cfg)
