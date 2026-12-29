# -*- coding: utf-8 -*-
"""Exact frozen-engine baseline expected by the Evaluation Agent.

These values are hashes of the RC7-R2.1.1 engine files, not hashes of the
working tree.  Execution refuses to start unless the local engine matches these
digests before any command is run.
"""
FROZEN_ENGINE_SHA = {
    "yuejian_eval.py": "175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09",
    "backends.py": "9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c",
    "span_backend.py": "70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c",
}
