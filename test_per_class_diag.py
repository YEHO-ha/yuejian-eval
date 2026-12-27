# -*- coding: utf-8 -*-
"""Tests for tools/per_class_diag.py: per-class P/R/F1 + confusion + error flows from probs."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import per_class_diag as PCD  # noqa: E402


def _row(gold, probs):
    return {"id": "x", "gold": gold, "order": ["supports", "refutes", "insufficient"], "probs": probs}


class Diag3(unittest.TestCase):
    def test_3class_metrics(self):
        rows = [
            _row("supports", [0.6, 0.3, 0.1]),   # ok
            _row("supports", [0.2, 0.3, 0.5]),   # -> insufficient (error)
            _row("refutes", [0.1, 0.7, 0.2]),    # ok
            _row("insufficient", [0.1, 0.2, 0.7])  # ok
        ]
        d = PCD.diagnose(rows, "3class")
        self.assertEqual(d["mode"], "3class")
        self.assertEqual(d["n"], 4)
        self.assertEqual(d["acc"], 0.75)
        self.assertEqual(d["confusion"]["supports"]["insufficient"], 1)
        self.assertEqual(d["per_class"]["supports"]["R"], 0.5)
        self.assertEqual(d["per_class"]["refutes"]["F1"], 1.0)
        self.assertEqual(d["per_class"]["insufficient"]["P"], 0.5)  # supports->insufficient counts as FP
        # macroF1 = (0.6667 + 1 + 0.6667)/3 = 0.7778
        self.assertAlmostEqual(d["macroF1"], 0.7778, places=3)
        self.assertEqual(d["error_flows"][0][:3], ["supports", "insufficient", 1])
        self.assertAlmostEqual(d["error_flows"][0][3], 0.5, places=3)


class DiagBinary(unittest.TestCase):
    def test_binary_excludes_insufficient_gold(self):
        rows = [
            _row("supports", [0.6, 0.3, 0.1]),   # supports ok
            _row("refutes", [0.3, 0.6, 0.1]),    # refutes ok
            _row("insufficient", [0.1, 0.2, 0.7])  # excluded in binary
        ]
        d = PCD.diagnose(rows, "binary")
        self.assertEqual(d["mode"], "binary")
        self.assertEqual(d["n"], 2)
        self.assertEqual(d["acc"], 1.0)
        self.assertEqual(set(d["classes"]), {"supports", "refutes"})

    def test_auto_detects_3class(self):
        rows = [_row("insufficient", [0.1, 0.2, 0.7])]
        self.assertEqual(PCD.diagnose(rows, "auto")["mode"], "3class")


class Cli(unittest.TestCase):
    def test_cli_writes_out(self):
        with tempfile.TemporaryDirectory() as td:
            data = os.path.join(td, "p.jsonl")
            out = os.path.join(td, "o.json")
            with open(data, "w", encoding="utf-8") as f:
                for r in [_row("supports", [0.6, 0.3, 0.1]), _row("refutes", [0.3, 0.6, 0.1])]:
                    f.write(json.dumps(r) + "\n")
            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            pr = subprocess.run([sys.executable, os.path.join(TOOLS, "per_class_diag.py"),
                                 "--data", data, "--mode", "binary", "--out", out],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
            self.assertEqual(pr.returncode, 0, pr.stderr)
            self.assertTrue(os.path.exists(out))
            with open(out, encoding="utf-8") as fh:
                got = json.load(fh)
            self.assertEqual(got["n"], 2)
            self.assertEqual(got["mode"], "binary")


if __name__ == "__main__":
    unittest.main()
