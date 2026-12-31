# -*- coding: utf-8 -*-
"""Explicitly-authorized third-party plugin loader.

The old implementation executed arbitrary Python in-process after hash checks.
That made the hash a *loader check*, not a sandbox.  This version keeps the
identity checks but adds an explicit authorization gate and runs plugin code in
a separate worker process with a timeout and (on POSIX) CPU/memory limits.

What this is: defense in depth against accidental/unknown plugins.
What this is not: a claim of a complete OS sandbox.  A malicious process with
the same user privileges can still do damage; the documentation says so.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

from .base import (TaskAdapter, DatasetAdapter, ModelAdapter, MetricPlugin,
                   DiagnosticPlugin, ReportPlugin, manifest_from_dict)
from .registry import PluginRegistry, PluginError
from .trust import TrustError, authorize

_KIND_CLASS = {
    "task": TaskAdapter,
    "dataset": DatasetAdapter,
    "model": ModelAdapter,
    "metric": MetricPlugin,
    "diagnostic": DiagnosticPlugin,
    "report": ReportPlugin,
}
_METHODS = {
    "task": ("supports",),
    "dataset": ("supports", "read"),
    "model": ("predict",),
    "metric": ("compute",),
    "diagnostic": ("diagnose",),
    "report": ("render",),
}


class ExternalPluginError(PluginError):
    pass


def sha256_file(path):
    import hashlib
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


def _worker_env(root, allow_network):
    """Whitelist the child environment; never inherit credentials or proxies."""
    allowed = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "COMSPEC",
               "PATHEXT", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
               "LANG", "LC_ALL", "HOME", "USERPROFILE")
    env = {k: os.environ[k] for k in allowed if k in os.environ}
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = root + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
    env["YJ_PLUGIN_ALLOW_NETWORK"] = "1" if allow_network else "0"
    return env


def _run_worker(module_path, class_name, manifest_path, method, args,
                timeout_seconds=10, memory_mb=512, allow_network=False):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    request = {
        "module": module_path, "class_name": class_name,
        "manifest_path": manifest_path, "method": method, "args": args,
        "timeout_seconds": timeout_seconds, "memory_mb": memory_mb,
        "allow_network": bool(allow_network),
    }
    fd, request_path = tempfile.mkstemp(prefix="yj_plugin_", suffix=".json")
    os.close(fd)
    try:
        with open(request_path, "w", encoding="utf-8") as fh:
            json.dump(request, fh, ensure_ascii=False)
        env = _worker_env(root, allow_network)
        proc = subprocess.run(
            [sys.executable, "-m", "agent.plugins.worker", request_path],
            cwd=root, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=float(timeout_seconds),
        )
    except subprocess.TimeoutExpired:
        raise ExternalPluginError("external plugin worker timed out after %ss" % timeout_seconds)
    finally:
        try:
            os.unlink(request_path)
        except OSError:
            pass
    marker = "YJ_PLUGIN_RESULT:"
    payload = None
    for line in reversed((proc.stdout or "").splitlines()):
        if line.startswith(marker):
            payload = json.loads(line[len(marker):])
            break
    if payload is None:
        raise ExternalPluginError("external plugin worker produced no result (rc=%s): %s" %
                                  (proc.returncode, (proc.stderr or "")[-800:]))
    if not payload.get("ok"):
        raise ExternalPluginError(payload.get("error") or "external plugin worker failed")
    return payload


class _Proxy:
    def __init__(self, manifest, module_path, class_name, manifest_path,
                 timeout_seconds, memory_mb, allow_network):
        self.manifest = manifest
        self._module_path = module_path
        self._class_name = class_name
        self._manifest_path = manifest_path
        self._timeout_seconds = timeout_seconds
        self._memory_mb = memory_mb
        self._allow_network = allow_network

    def _call(self, method, args):
        payload = _run_worker(self._module_path, self._class_name, self._manifest_path,
                              method, list(args), timeout_seconds=self._timeout_seconds,
                              memory_mb=self._memory_mb, allow_network=self._allow_network)
        return payload.get("result")

    def describe(self):
        return self.manifest.to_dict()

    def check_dependencies(self):
        return {"ok": True, "missing": [], "checked_in": "worker"}


def _proxy_class(kind):
    base = _KIND_CLASS.get(kind) or object
    attrs = {}
    for name in _METHODS.get(kind, ()):
        def _method(self, *args, _name=name):
            return self._call(_name, args)
        attrs[name] = _method
    return type("ExternalPluginProxy", (_Proxy, base), attrs)


def run_external_plugin(module_path, manifest_path=None, allowed_roots=None,
                        approved_sha256=None, expected_kind=None,
                        class_name="Plugin", allow_execution=False,
                        trust_store_path=None, timeout_seconds=None,
                        memory_mb=None, allow_network=None):
    """Authorize and execute a plugin in a worker; return a proxy plus manifest."""
    module_path = os.path.abspath(os.path.expanduser(str(module_path or "")))
    if not os.path.isfile(module_path):
        raise ExternalPluginError("external plugin file not found: %s" % module_path)
    if manifest_path:
        manifest_path = os.path.abspath(os.path.expanduser(str(manifest_path)))
        if not os.path.isfile(manifest_path):
            raise ExternalPluginError("external plugin manifest not found: %s" % manifest_path)
        if not _inside(manifest_path, [os.path.dirname(module_path)]):
            raise ExternalPluginError("manifest must be beside the plugin file")
    digest = sha256_file(module_path)
    try:
        policy = authorize(module_path, digest, allowed_roots, approved_sha256,
                           allow_execution=allow_execution,
                           trust_store_path=trust_store_path,
                           expected_kind=expected_kind)
    except TrustError as exc:
        raise ExternalPluginError(str(exc))
    policy["timeout_seconds"] = float(timeout_seconds if timeout_seconds is not None
                                      else policy["timeout_seconds"])
    policy["memory_mb"] = int(memory_mb if memory_mb is not None else policy["memory_mb"])
    if allow_network is not None:
        policy["allow_network"] = bool(allow_network)
    described = _run_worker(module_path, class_name, manifest_path, "describe", [],
                            timeout_seconds=policy["timeout_seconds"],
                            memory_mb=policy["memory_mb"],
                            allow_network=policy["allow_network"])
    manifest = manifest_from_dict(described["manifest"])
    if expected_kind and manifest.kind != expected_kind:
        raise ExternalPluginError("external plugin kind %s != expected %s" %
                                  (manifest.kind, expected_kind))
    proxy_cls = _proxy_class(manifest.kind)
    plugin = proxy_cls(manifest, module_path, class_name, manifest_path,
                       policy["timeout_seconds"], policy["memory_mb"],
                       policy["allow_network"])
    return {"manifest": manifest.to_dict(), "plugin": plugin, "sha256": digest,
            "policy": {k: policy[k] for k in ("timeout_seconds", "memory_mb",
                                               "allow_network", "explicitly_authorized")}}


def load_external_plugin(module_path, manifest_path=None, allowed_roots=None,
                         approved_sha256=None, expected_kind=None,
                         class_name="Plugin", register_into=None, replace=False,
                         allow_execution=False, trust_store_path=None,
                         timeout_seconds=None, memory_mb=None, allow_network=None):
    """Backward-compatible name for :func:`run_external_plugin`.

    ``allow_execution=True`` is mandatory unless the digest is in an explicit
    trust store.  The returned plugin is a worker proxy, not an in-process
    object.
    """
    loaded = run_external_plugin(
        module_path, manifest_path=manifest_path, allowed_roots=allowed_roots,
        approved_sha256=approved_sha256, expected_kind=expected_kind,
        class_name=class_name, allow_execution=allow_execution,
        trust_store_path=trust_store_path, timeout_seconds=timeout_seconds,
        memory_mb=memory_mb, allow_network=allow_network)
    if register_into is not None:
        if not isinstance(register_into, PluginRegistry):
            raise ExternalPluginError("register_into must be a PluginRegistry")
        register_into.register(loaded["plugin"], replace=replace)
    return loaded
