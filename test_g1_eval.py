# -*- coding: utf-8 -*-
"""Tests for tools/g1_eval.py: 3-class metrics + bootstrap CI + confidence gate + contamination gate."""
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
import g1_eval as G  # noqa: E402

POS = ["supports", "refutes", "insufficient"]


def _row(gold, probs):
    return {"id": "x", "gold": gold, "order": POS, "probs": probs}


FIXTURE = [
    _row("supports", [0.6, 0.3, 0.1]),      # ok
    _row("supports", [0.2, 0.3, 0.5]),      # -> insufficient (err)
    _row("refutes", [0.1, 0.7, 0.2]),       # ok
    _row("refutes", [0.5, 0.4, 0.1]),       # -> supports (err)
    _row("insufficient", [0.1, 0.2, 0.7]),  # ok
    _row("insufficient", [0.2, 0.6, 0.2]),  # -> refutes (err)
]


class Metrics(unittest.TestCase):
    def test_3class_symmetric(self):
        r = G.evaluate(FIXTURE)
        self.assertEqual(r["n"], 6)
        self.assertEqual(r["classes"], POS)
        self.assertEqual(r["accuracy"], 0.5)
        self.assertAlmostEqual(r["macro_f1"], 0.5, places=6)
        for c in POS:
            self.assertAlmostEqual(r["per_class"][c]["precision"], 0.5, places=6)
            self.assertAlmostEqual(r["per_class"][c]["recall"], 0.5, places=6)
        self.assertEqual(r["confusion"]["supports"]["insufficient"], 1)
        self.assertEqual(r["confusion"]["refutes"]["supports"], 1)

    def test_ci_deterministic_and_ordered(self):
        a = G.evaluate(FIXTURE)
        b = G.evaluate(FIXTURE)
        self.assertEqual(a["ci"], b["ci"])  # seeded -> deterministic
        ci = a["ci"]["macro_f1"]
        self.assertLessEqual(ci["lo"], ci["point"])
        self.assertLessEqual(ci["point"], ci["hi"])


class Gate(unittest.TestCase):
    def test_gate_math(self):
        r = G.evaluate(FIXTURE, gate=0.6)
        g = r["gate"]
        self.assertAlmostEqual(g["coverage"], 4 / 6, places=6)
        self.assertAlmostEqual(g["precision_on_covered"], 0.75, places=6)
        self.assertAlmostEqual(g["macro_f1_on_covered"], 0.777778, places=5)


class Overlap(unittest.TestCase):
    def test_exact_and_near(self):
        res = G.overlap_gate(["abc", "xyz", "abcdef"], ["abc", "abcdef"])
        self.assertEqual(res["n"], 3)
        self.assertEqual(res["exact_dup"], 2)
        self.assertAlmostEqual(res["exact_frac"], 2 / 3, places=6)
        self.assertGreaterEqual(res["near_dup_ge0.9"], 2)


class Selftest(unittest.TestCase):
    def test_selftest_deterministic(self):
        r1 = G.evaluate(G._selftest_rows(), gate=0.6)
        r2 = G.evaluate(G._selftest_rows(), gate=0.6)
        self.assertEqual(r1, r2)
        self.assertEqual(r1["n"], 60)


class Cli(unittest.TestCase):
    def test_cli_writes_out(self):
        with tempfile.TemporaryDirectory() as td:
            data = os.path.join(td, "p.jsonl")
            out = os.path.join(td, "o.json")
            with open(data, "w", encoding="utf-8", newline="\n") as f:
                for r in FIXTURE:
                    f.write(json.dumps(r) + "\n")
            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            pr = subprocess.run([sys.executable, os.path.join(TOOLS, "g1_eval.py"),
                                 "--data", data, "--gate", "0.6", "--out", out],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
            self.assertEqual(pr.returncode, 0, pr.stderr)
            with open(out, encoding="utf-8") as fh:
                got = json.load(fh)
            self.assertEqual(got["n"], 6)
            self.assertEqual(got["accuracy"], 0.5)


if __name__ == "__main__":
    unittest.main()
