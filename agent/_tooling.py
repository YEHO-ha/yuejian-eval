# -*- coding: utf-8 -*-
"""Import a tool module from source checkout (``tools``) or wheel (``yuejian_tools``)."""
from __future__ import annotations

import importlib


def tool_module(name):
    last = None
    for prefix in ("tools", "yuejian_tools"):
        try:
            return importlib.import_module(prefix + "." + name)
        except ImportError as exc:
            last = exc
    raise last
