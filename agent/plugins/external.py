# -*- coding: utf-8 -*-
"""Hash-checked loader for third-party plugins.

The loader never changes the frozen engine.  It only imports a single approved
Python file under an allowed root, validates a `yuejian.plugin.v1` manifest, and
registers the instance into a PluginRegistry.  Path traversal, hash mismatch and
unknown plugin kinds fail closed.
"""
from __future__ import annotations

import importlib.util
import os
import hashlib

from .base import (TaskAdapter, DatasetAdapter, ModelAdapter, MetricPlugin,
                   DiagnosticPlugin, ReportPlugin, manifest_from_dict)
from .registry import PluginRegistry, PluginError

_KIND_CLASS = {
    "task": TaskAdapter,
    "dataset": DatasetAdapter,
    "model": ModelAdapter,
    "metric": MetricPlugin,
    "diagnostic": DiagnosticPlugin,
    "report": ReportPlugin,
}


class ExternalPluginError(PluginError):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _inside(path, roots):
    real = os.path.realpath(path)
    for root in roots or []:
        if os.path.commonpath([real, os.path.realpath(root)]) == os.path.realpath(root):
            return True
    return False


def load_external_plugin(module_path, manifest_path=None, allowed_roots=None,
                         approved_sha256=None, expected_kind=None,
                         class_name="Plugin", register_into=None, replace=False):
    """Load one third-party plugin file and optionally register it.

    Returns ``{"manifest": ..., "plugin": instance, "sha256": ...}``.
    """
    module_path = os.path.abspath(os.path.expanduser(str(module_path or "")))
    if not os.path.isfile(module_path):
        raise ExternalPluginError("external plugin file not found: %s" % module_path)
    roots = [os.path.abspath(x) for x in (allowed_roots or [])]
    if not roots:
        raise ExternalPluginError("external plugin loading requires allowed_roots")
    if not _inside(module_path, roots):
        raise ExternalPluginError("external plugin is outside allowed_roots")
    digest = sha256_file(module_path)
    if not approved_sha256 or digest.lower() != str(approved_sha256).lower():
        raise ExternalPluginError("external plugin SHA256 is not approved: %s" % digest)
    spec = importlib.util.spec_from_file_location("yj_external_plugin", module_path)
    if spec is None or spec.loader is None:
        raise ExternalPluginError("cannot import external plugin")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw_manifest = getattr(module, "MANIFEST", None)
    if manifest_path:
        import json
        with open(manifest_path, encoding="utf-8-sig") as fh:
            raw_manifest = json.load(fh)
    if not isinstance(raw_manifest, dict):
        raise ExternalPluginError("external plugin must expose a MANIFEST object")
    manifest = manifest_from_dict(raw_manifest)
    if expected_kind and manifest.kind != expected_kind:
        raise ExternalPluginError("external plugin kind %s != expected %s" %
                                  (manifest.kind, expected_kind))
    cls = getattr(module, class_name, None)
    if cls is None:
        raise ExternalPluginError("external plugin class %s not found" % class_name)
    plugin = cls() if isinstance(cls, type) else cls
    base = _KIND_CLASS.get(manifest.kind)
    if base is not None and not isinstance(plugin, base):
        raise ExternalPluginError("external plugin does not implement %s" % manifest.kind)
    if not hasattr(plugin, "manifest"):
        plugin.manifest = manifest
    else:
        plugin.manifest = manifest
    if register_into is not None:
        if not isinstance(register_into, PluginRegistry):
            raise ExternalPluginError("register_into must be a PluginRegistry")
        register_into.register(plugin, replace=replace)
    return {"manifest": manifest.to_dict(), "plugin": plugin, "sha256": digest}
