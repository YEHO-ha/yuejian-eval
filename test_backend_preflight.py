"""Tests for tools/backend_preflight.py (I06 gap B: no silent coverage-0).

ML-free: check() takes an injectable torch_available flag; the assertion path is exercised by
patching check(). We never require torch/transformers to be installed to run these tests.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import backend_preflight as bp  # noqa: E402


class TestBackendPreflight(unittest.TestCase):
    def test_disabled_torch_reported(self):
        problems = bp.check(torch_available=False)
        self.assertTrue(any("PyTorch unavailable" in p for p in problems))

    def test_assert_raises_when_problems(self):
        original = bp.check
        bp.check = lambda *a, **k: ["forced problem"]
        try:
            with self.assertRaises(RuntimeError):
                bp.assert_backend_available()
        finally:
            bp.check = original

    def test_assert_ok_only_when_clean(self):
        if not bp.check():  # only when this environment really has a usable torch+transformers
            self.assertTrue(bp.assert_backend_available())


if __name__ == "__main__":
    unittest.main()
