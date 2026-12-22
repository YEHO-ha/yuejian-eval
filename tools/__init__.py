"""YueJian Eval workbench tool suite.

The individual modules (service_pipeline, audit_data, acceptance, annotate_kit,
stress_report, ...) are written as standalone scripts that import each other by
flat name (``import audit_data as ad``).  Shipping them inside this package keeps
those imports working: the shim below puts this directory on ``sys.path`` so that
``from yuejian_tools import service_pipeline`` resolves its own dependencies.

They stay runnable as scripts too (``python tools/service_pipeline.py --help``).
"""
import os as _os
import sys as _sys

_DIR = _os.path.dirname(_os.path.abspath(__file__))
if _DIR not in _sys.path:
    _sys.path.insert(0, _DIR)
