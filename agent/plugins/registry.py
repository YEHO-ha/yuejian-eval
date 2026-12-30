# -*- coding: utf-8 -*-
"""Plugin registry with version, dependency, permission and test checks."""
from __future__ import annotations

from .base import PLUGIN_KINDS, PLUGIN_SCHEMA, PluginManifest, manifest_from_dict
from ..contracts import AgentError


class PluginError(AgentError):
    pass


class PluginRegistry:
    def __init__(self):
        self._plugins = {}

    def register(self, plugin, replace=False):
        manifest = getattr(plugin, "manifest", None)
        if isinstance(manifest, dict):
            manifest = manifest_from_dict(manifest)
        if not isinstance(manifest, PluginManifest):
            raise PluginError("plugin has no valid manifest")
        manifest.validate()
        key = (manifest.id, manifest.kind)
        if key in self._plugins and not replace:
            old = self._plugins[key].manifest
            if old.version != manifest.version:
                raise PluginError("plugin version conflict for %s/%s: %s vs %s" %
                                  (manifest.id, manifest.kind, old.version, manifest.version))
            raise PluginError("duplicate plugin: %s/%s" % (manifest.id, manifest.kind))
        self._plugins[key] = plugin
        return manifest.to_dict()

    def get(self, plugin_id, kind=None):
        matches = [p for (pid, pkind), p in self._plugins.items()
                   if pid == plugin_id and (kind is None or pkind == kind)]
        if not matches:
            raise PluginError("plugin not found: %s" % plugin_id)
        if len(matches) > 1:
            raise PluginError("plugin id is ambiguous across kinds: %s" % plugin_id)
        return matches[0]

    def list(self, kind=None):
        out = []
        for (pid, pkind), plugin in sorted(self._plugins.items()):
            if kind and pkind != kind:
                continue
            out.append(plugin.describe())
        return out

    def validate(self):
        kinds = {p.manifest.kind for p in self._plugins.values()}
        missing = [k for k in PLUGIN_KINDS if k not in kinds]
        errors = []
        for (pid, pkind), plugin in self._plugins.items():
            try:
                plugin.manifest.validate()
                deps = plugin.check_dependencies()
                if not deps.get("ok", False):
                    errors.append("%s: missing dependencies %s" % (pid, deps.get("missing")))
            except Exception as exc:
                errors.append("%s: %s" % (pid, exc))
        return {"ok": not missing and not errors, "kinds": sorted(kinds),
                "missing_kinds": missing, "errors": errors,
                "n_plugins": len(self._plugins)}


def _load_builtins(registry):
    from .builtin import register_builtins
    register_builtins(registry)


def default_registry():
    registry = PluginRegistry()
    _load_builtins(registry)
    return registry
