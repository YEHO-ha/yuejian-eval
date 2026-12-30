# -*- coding: utf-8 -*-
"""Unified plugin infrastructure for Evaluation Agent 0.6 (P9-03)."""
from .base import (TaskAdapter, DatasetAdapter, ModelAdapter, MetricPlugin,
                   DiagnosticPlugin, ReportPlugin, PluginManifest, PLUGIN_KINDS)
from .registry import PluginRegistry, PluginError, default_registry

__all__ = [
    "TaskAdapter", "DatasetAdapter", "ModelAdapter", "MetricPlugin",
    "DiagnosticPlugin", "ReportPlugin", "PluginManifest", "PLUGIN_KINDS",
    "PluginRegistry", "PluginError", "default_registry",
]
