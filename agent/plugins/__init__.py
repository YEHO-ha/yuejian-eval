# -*- coding: utf-8 -*-
"""Unified plugin infrastructure for Evaluation Agent 0.6 (P9-03)."""
from .base import (TaskAdapter, DatasetAdapter, ModelAdapter, MetricPlugin,
                   DiagnosticPlugin, ReportPlugin, PluginManifest, PLUGIN_KINDS)
from .registry import PluginRegistry, PluginError, default_registry
from .external import ExternalPluginError, load_external_plugin, run_external_plugin
from .trust import TrustError

__all__ = [
    "TaskAdapter", "DatasetAdapter", "ModelAdapter", "MetricPlugin",
    "DiagnosticPlugin", "ReportPlugin", "PluginManifest", "PLUGIN_KINDS",
    "PluginRegistry", "PluginError", "default_registry",
    "ExternalPluginError", "load_external_plugin", "run_external_plugin",
    "TrustError",
]
