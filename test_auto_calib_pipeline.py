# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import calib_auto as ca  # noqa: E402

TOOL = os.path.join(HERE, "tools", "service_pipeline.py")
O = ["supports", "refutes", "insufficient"]


def _rows(spec):
    return [{"id": str(i), "order": O, "probs": p, "gold": g} for i, (p, g) in enumerate(spec)]


def _mixed():
    """6 supports over-abstained + 4 insufficient + 2 refutes -> mean p_supports ~.25 (enabled)."""
    s = [([0.40, 0.05, 0.55], "supports") for _ in range(6)]
    s += [([0.10, 0.05, 0.85], "insufficient") for _ in range(4)]
    s += [([0.10, 0.80, 0.10], "refutes") for _ in range(2)]
    return s


def _write(rows, d):
    p = os.path.join(d, "p.jsonl")
    with open(p, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    return p


class AdjustUnit(unittest.TestCase):
    def test_adjust_renormalises_and_guards(self):
        spec = _mixed()
        rows, info = ca.adjust_probs(_rows(spec))
        self.assertTrue(info["enabled"])
        for r in rows:
            self.assertAlmostEqual(sum(r["probs"]), 1.0, places=6)
        # the 6 over-abstained supports rows were close runner-ups -> boosted to top
        top = [r["order"][max(range(3), key=lambda i: r["probs"][i])] for r in rows[:6]]
        self.assertTrue(all(t == "supports" for t in top))

    def test_adjust_disabled_unchanged(self):
        spec = [([0.80, 0.10, 0.10], "supports") for _ in range(10)]
        rows, info = ca.adjust_probs(_rows(spec))
        self.assertFalse(info["enabled"])
        for r in rows:
            self.assertAlmostEqual(sum(r["probs"]), 1.0, places=6)
            self.assertEqual(r["order"][max(range(3), key=lambda i: r["probs"][i])], "supports")


class PipelineCli(unittest.TestCase):
    def test_auto_calib_flag_enabled(self):
        d = tempfile.mkdtemp()
        p = _write(_rows(_mixed()), d)
        pr = subprocess.run([sys.executable, TOOL, "--probs", p, "--auto-calib"],
                            capture_output=True, text=True)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        rep = json.loads(pr.stdout)
        self.assertIn("auto_calib", rep)
        self.assertTrue(rep["auto_calib"]["enabled"])

    def test_no_flag_no_key(self):
        d = tempfile.mkdtemp()
        p = _write(_rows([([0.8, 0.1, 0.1], "supports")]), d)
        pr = subprocess.run([sys.executable, TOOL, "--probs", p], capture_output=True, text=True)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        rep = json.loads(pr.stdout)
        self.assertNotIn("auto_calib", rep)


if __name__ == "__main__":
    unittest.main()
