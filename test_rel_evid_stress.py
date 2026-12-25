"""Tests for tools/rel_evid_stress.py (relation evidence-count stress, SELECTION_PREREQ_20261225). ML-free.

What matters: argmax/coverage correctness; the coverage selector picks the correct candidate; mechanism
direction — a confident refutes-distractor collapses all_mean/all_maxcf while selection keeps oracle.
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import rel_evid_stress as rs  # noqa: E402


class TestCore(unittest.TestCase):
    def test_argmax(self):
        self.assertEqual(rs._argmax([0.6, 0.2, 0.2]), "supports")
        self.assertEqual(rs._argmax([0.1, 0.8, 0.1]), "refutes")
        self.assertEqual(rs._argmax([0.1, 0.1, 0.8]), "insufficient")

    def test_coverage(self):
        self.assertAlmostEqual(rs.coverage("alpha beta gamma", "alpha beta gamma delta"), 1.0, places=4)
        self.assertAlmostEqual(rs.coverage("alpha beta gamma", "omega sigma theta"), 0.0, places=4)

    def test_norm_prob_pads(self):
        self.assertEqual(len(rs._norm_prob([0.5])), 3)
        self.assertEqual(rs._norm_prob([0.5]) [1:], [0.0, 0.0])


class TestSelectorMechanism(unittest.TestCase):
    def test_selection_beats_all(self):
        row = {"id": "x", "claim": "alpha beta gamma delta", "gold": "supports",
               "candidates": [
                   {"pid": "c", "text": "alpha beta gamma delta", "correct": True, "probs": [0.60, 0.20, 0.20]},
                   {"pid": "d", "text": "omega sigma theta kappa", "correct": False, "probs": [0.02, 0.96, 0.02]},
               ]}
        o, am, ac, se, hit = rs.row_arms(row, 2)
        self.assertTrue(o)     # oracle (correct only) right
        self.assertFalse(am)   # mean pulled to refutes -> wrong
        self.assertFalse(ac)   # most-confident = distractor -> wrong
        self.assertTrue(se)    # coverage selector keeps correct -> right
        self.assertTrue(hit)

    def test_k1_all_equal_oracle(self):
        row = {"id": "y", "claim": "alpha beta", "gold": "refutes",
               "candidates": [{"pid": "c", "text": "alpha beta", "correct": True, "probs": [0.05, 0.9, 0.05]},
                              {"pid": "d", "text": "zzz", "correct": False, "probs": [0.9, 0.05, 0.05]}]}
        o, am, ac, se, hit = rs.row_arms(row, 1)
        self.assertTrue(o and am and ac and se)
        self.assertTrue(hit)


class TestRunAndCli(unittest.TestCase):
    def test_run_demo(self):
        rows = rs.synthetic_demo(n=12, seed=3, n_distract=4)
        rep = rs.run(rows, [1, 2, 5])
        self.assertIn("curve", rep)
        c2 = rep["curve"]["2"]
        self.assertGreaterEqual(c2["selector_acc"], 0.99)   # selector near perfect on demo
        self.assertGreaterEqual(c2["selected"], 0.99)
        self.assertLess(c2["all_mean"], c2["oracle"])       # all-evidence collapses
        self.assertAlmostEqual(rep["curve"]["1"]["selected"], rep["curve"]["1"]["oracle"], places=4)

    def test_cli_demo(self):
        out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "rel_evid_stress.py"),
                              "--demo", "--K", "1,2,5"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        rep = json.loads(out.stdout)
        self.assertEqual(len(rep["curve"]), 3)


if __name__ == "__main__":
    unittest.main()
