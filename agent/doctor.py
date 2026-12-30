# -*- coding: utf-8 -*-
"""Actionable first-use diagnostics; no hidden network, model or GPU calls."""
from __future__ import annotations

import hashlib
import importlib.util
import os
import tempfile

from .frozen import FROZEN_ENGINE_SHA
from .plugins import default_registry


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_doctor(root=None):
    root = os.path.abspath(root or os.path.dirname(os.path.dirname(__file__)))
    checks = []
    for name, expected in FROZEN_ENGINE_SHA.items():
        path = os.path.join(root, name)
        actual = _sha(path) if os.path.isfile(path) else None
        checks.append({"code": "ENGINE_" + name.replace(".", "_").upper(),
                       "ok": actual == expected, "expected": expected, "actual": actual,
                       "help": "restore the frozen RC7 engine file; do not edit it"})
    try:
        validation = default_registry().validate()
        checks.append({"code": "PLUGIN_REGISTRY", "ok": bool(validation.get("ok")),
                       "detail": validation, "help": "run `yuejian-agent plugins validate`"})
    except Exception as exc:
        checks.append({"code": "PLUGIN_REGISTRY", "ok": False, "detail": str(exc),
                       "help": "inspect the plugin manifest and dependencies"})
    for code, module in (("OPEN3D", "open3d"), ("TORCH", "torch"),
                         ("TRANSFORMERS", "transformers")):
        checks.append({"code": "OPTIONAL_" + code,
                       "ok": bool(importlib.util.find_spec(module)),
                       "help": "install the optional extra only when you need this backend"})
    try:
        fd, probe = tempfile.mkstemp(prefix="yj_doctor_", suffix=".tmp")
        os.close(fd)
        os.unlink(probe)
        checks.append({"code": "WRITE_TEMP", "ok": True, "help": ""})
    except Exception as exc:
        checks.append({"code": "WRITE_TEMP", "ok": False, "detail": str(exc),
                       "help": "choose a writable run/data directory"})
    from . import __version__ as agent_version
    required = [c for c in checks if not c["code"].startswith("OPTIONAL_")]
    return {"schema": "yuejian.doctor.v1", "ok": all(c["ok"] for c in required),
            "agent_version": agent_version,
            "checks": checks,
            "notes": ["Optional dependencies are allowed to be absent; tasks requiring them return a clear BLOCKED reason.",
                      "No model, network or GPU call is made by doctor."]}
