# -*- coding: utf-8 -*-
"""Isolated worker process for one explicitly authorized external plugin call.

Protocol: ``python -m agent.plugins.worker <request.json>``; the worker prints
exactly one ``YJ_PLUGIN_RESULT:<json>`` line on stdout.  Plugin stdout is
captured so it cannot forge that marker.  This is process separation plus a
timeout/resource policy, not a general-purpose OS sandbox.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys
import traceback


def _limit_resources(memory_mb, cpu_seconds):
    try:
        import resource
        if memory_mb:
            limit = int(memory_mb) * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        if cpu_seconds:
            seconds = max(1, int(float(cpu_seconds)))
            resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 1))
    except (ImportError, OSError, ValueError):
        # Windows has no resource module; the parent still enforces timeout.
        return


def _base_class(kind):
    from .base import TaskAdapter, DatasetAdapter, ModelAdapter, MetricPlugin, DiagnosticPlugin, ReportPlugin
    return {
        "task": TaskAdapter, "dataset": DatasetAdapter, "model": ModelAdapter,
        "metric": MetricPlugin, "diagnostic": DiagnosticPlugin, "report": ReportPlugin,
    }.get(kind)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print("YJ_PLUGIN_RESULT:" + json.dumps({"ok": False, "error": "request path required"}))
        return 2
    with open(argv[0], encoding="utf-8-sig") as fh:
        request = json.load(fh)
    _limit_resources(request.get("memory_mb"), request.get("timeout_seconds"))
    if not request.get("allow_network"):
        import socket

        class _BlockedSocket(socket.socket):
            def __init__(self, *args, **kwargs):
                raise OSError("NETWORK_BLOCKED_BY_PLUGIN_POLICY")

        socket.socket = _BlockedSocket
    module_path = os.path.abspath(request["module"])
    class_name = request.get("class_name", "Plugin")
    method = request.get("method", "describe")
    args = request.get("args") or []
    try:
        spec = importlib.util.spec_from_file_location("yj_external_plugin", module_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot import external plugin")
        module = importlib.util.module_from_spec(spec)
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            spec.loader.exec_module(module)
            raw_manifest = getattr(module, "MANIFEST", None)
            if request.get("manifest_path"):
                with open(request["manifest_path"], encoding="utf-8-sig") as fh:
                    raw_manifest = json.load(fh)
            if not isinstance(raw_manifest, dict):
                raise RuntimeError("external plugin must expose a MANIFEST object")
            from .base import manifest_from_dict
            manifest = manifest_from_dict(raw_manifest)
            cls = getattr(module, class_name, None)
            if cls is None:
                raise RuntimeError("external plugin class %s not found" % class_name)
            plugin = cls() if isinstance(cls, type) else cls
            base = _base_class(manifest.kind)
            if base is not None and not isinstance(plugin, base):
                raise RuntimeError("external plugin does not implement %s" % manifest.kind)
            payload = manifest.to_dict()
            if method == "describe":
                result = payload
            else:
                result = getattr(plugin, method)(*args)
        print("YJ_PLUGIN_RESULT:" + json.dumps(
            {"ok": True, "manifest": payload, "result": result},
            ensure_ascii=False, default=str))
        return 0
    except Exception as exc:
        print("YJ_PLUGIN_RESULT:" + json.dumps(
            {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
             "traceback": traceback.format_exc()}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
