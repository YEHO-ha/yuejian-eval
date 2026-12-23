# -*- coding: utf-8 -*-
"""Fixture-location resolution tests for check_examples (installed-wheel layout bug guard)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from tools.check_examples import _find_fixture  # noqa: E402


class FixtureResolutionTest(unittest.TestCase):
    def _pkg(self, base):
        # simulate an installed wheel package dir: <tmp>/pkg/check_examples.py
        pkg = Path(base) / "pkg"
        pkg.mkdir(parents=True, exist_ok=True)
        (pkg / "check_examples.py").write_text("# stub", encoding="utf-8")
        return pkg

    def test_installed_wheel_demo_layout(self):
        with tempfile.TemporaryDirectory() as td:
            pkg = self._pkg(td)
            demo = pkg / "data" / "demo"
            demo.mkdir(parents=True)
            target = demo / "examples.jsonl"
            target.write_text("{}\n", encoding="utf-8")
            found = _find_fixture(pkg / "check_examples.py")
            self.assertEqual(Path(found).resolve(), target.resolve())

    def test_source_flat_layout(self):
        with tempfile.TemporaryDirectory() as td:
            # source: <repo>/tools/check_examples.py with <repo>/data/examples.jsonl
            repo = Path(td) / "repo"
            tools = repo / "tools"
            tools.mkdir(parents=True)
            (tools / "check_examples.py").write_text("# stub", encoding="utf-8")
            data = repo / "data"
            data.mkdir()
            target = data / "examples.jsonl"
            target.write_text("{}\n", encoding="utf-8")
            found = _find_fixture(tools / "check_examples.py")
            self.assertEqual(Path(found).resolve(), target.resolve())

    def test_missing_raises(self):
        with tempfile.TemporaryDirectory() as td:
            pkg = self._pkg(td)
            with self.assertRaises(FileNotFoundError):
                _find_fixture(pkg / "check_examples.py")


if __name__ == "__main__":
    unittest.main()
