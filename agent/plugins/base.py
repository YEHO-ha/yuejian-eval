# -*- coding: utf-8 -*-
"""Plugin contracts shared by the six P9 plugin categories.

A plugin is a declarative, versioned capability.  It must expose a manifest with
an input/output contract, capabilities, dependencies, permissions and at least
one independent test reference.  Plugins are not allowed to execute arbitrary
commands; the registry only wires allow-listed built-ins (or explicitly
approved, hash-checked custom plugins).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from ..contracts import AgentError

PLUGIN_SCHEMA = "yuejian.plugin.v1"
PLUGIN_KINDS = ("task", "dataset", "model", "metric", "diagnostic", "report")
PERMISSIONS = {"read_dataset", "write_run_dir", "load_model", "network", "gpu"}
_REQUIRED = ("schema", "id", "version", "kind", "contract", "capabilities",
             "permissions", "tests")


def _semver(value):
    return bool(re.match(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$", str(value or "")))


@dataclass
class PluginManifest:
    id: str
    version: str
    kind: str
    contract: Dict[str, Any]
    capabilities: Dict[str, Any]
    dependencies: List[str] = field(default_factory=list)
    permissions: List[str] = field(default_factory=list)
    tests: List[str] = field(default_factory=list)
    license: str = "project-internal"
    provenance: str = ""
    schema: str = PLUGIN_SCHEMA

    def to_dict(self):
        return asdict(self)

    def validate(self):
        data = self.to_dict()
        missing = [key for key in _REQUIRED if data.get(key) in (None, "", [], {})]
        if missing:
            raise AgentError("plugin manifest missing: %s" % ", ".join(missing))
        if data["schema"] != PLUGIN_SCHEMA:
            raise AgentError("unsupported plugin schema: %s" % data["schema"])
        if data["kind"] not in PLUGIN_KINDS:
            raise AgentError("unsupported plugin kind: %s" % data["kind"])
        if not _semver(data["version"]):
            raise AgentError("plugin version must be semver: %s" % data["version"])
        if not isinstance(data["contract"], dict) or not {"input", "output"}.issubset(data["contract"]):
            raise AgentError("plugin contract needs input and output")
        if not isinstance(data["capabilities"], dict):
            raise AgentError("plugin capabilities must be an object")
        if not isinstance(data["permissions"], list) or any(p not in PERMISSIONS for p in data["permissions"]):
            raise AgentError("plugin has unsupported permission")
        if not isinstance(data["dependencies"], list) or not isinstance(data["tests"], list):
            raise AgentError("plugin dependencies/tests must be lists")
        return True


class BasePlugin:
    manifest: PluginManifest

    def describe(self):
        return self.manifest.to_dict()

    def check_dependencies(self):
        """Built-ins are stdlib-only by default; optional deps are reported."""
        return {"ok": True, "missing": []}


class TaskAdapter(BasePlugin):
    """Maps a declared task/contract to an executable plan or runner."""

    def supports(self, task_spec):
        raise NotImplementedError


class DatasetAdapter(BasePlugin):
    """Reads and profiles a dataset format without modifying the source."""

    def supports(self, path):
        raise NotImplementedError

    def read(self, path, limit=None):
        raise NotImplementedError


class ModelAdapter(BasePlugin):
    """Loads predictions or a constrained model."""
    needs_gpu = False

    def predict(self, rows, task):
        raise NotImplementedError


class MetricPlugin(BasePlugin):
    """Computes metrics from gold/prediction pairs."""

    def compute(self, pairs, task=None):
        raise NotImplementedError


class DiagnosticPlugin(BasePlugin):
    """Produces traceable diagnostic facts, never ungrounded causes."""

    def diagnose(self, rows, metrics, task=None):
        raise NotImplementedError


class ReportPlugin(BasePlugin):
    """Renders a deterministic report from a records object."""

    def render(self, records, out_path=None):
        raise NotImplementedError


def manifest_from_dict(data):
    if not isinstance(data, dict):
        raise AgentError("plugin manifest must be an object")
    allowed = set(PluginManifest.__dataclass_fields__.keys())
    unknown = set(data) - allowed
    if unknown:
        raise AgentError("unknown plugin manifest fields: %s" % sorted(unknown))
    m = PluginManifest(**data)
    m.validate()
    return m
