# -*- coding: utf-8 -*-
"""Exact frozen-engine baseline expected by the Evaluation Agent.

These values are hashes of the RC7-R2.1.1 engine files, not hashes of the
working tree.  Execution refuses to start unless the local engine matches these
digests before any command is run.
"""
FROZEN_ENGINE_SHA = {
    "yuejian_eval.py": "61d46b9d1979f371c9ea3ff12163a7b3480c98f9d2105d83c8697887d4c61671",
    "backends.py": "ca270e3ec592efb579366bfc074027bf904efa054073ea1a3bbfb6c4d9d75796",
    "span_backend.py": "24371897ff9634e634e782d6ed35950f19980b64a54f4930587ee780d7b024e5",
}
