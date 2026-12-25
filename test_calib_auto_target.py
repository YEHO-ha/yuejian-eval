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

TOOL = os.path.join(HERE, "tools", "calib_auto.py")
O = ["supports", "refutes", "insufficient"]


def _rows(spec):
    return [{"id": str(i), "order": O, "probs": p, "gold": g} for i, (p, g) in enumerate(spec)]


def _mixed_refutes():
    # refutes under-predicted: mean p_refutes low; refutes close runner-up
    s = [([0.55, 0.40, 0.05], "refutes") for _ in range(6)]
    s += [([0.85, 0.10, 0.05], "supports") for _ in range(4)]
    s += [([0.10, 0.10, 0.80], "insufficient") for _ in range(2)]
    return s


class TargetClass(unittest.TestCase):
    def test_boost_refutes(self):
        rows, info = ca.adjust_probs(_rows(_mixed_refutes()), trigger=0.30, target_class="refutes")
        self.assertTrue(info["enabled"])          # mean p_refutes ~ .27 < .30
        self.assertEqual(info["target_class"], "refutes")
        top = [r["order"][max(range(3), key=lambda i: r["probs"][i])] for r in rows[:6]]
        self.assertTrue(all(t == "refutes" for t in top))

    def test_default_still_supports(self):
        rows, info = ca.adjust_probs(_rows(_mixed_refutes()), trigger=0.30)
        self.assertEqual(info["target_class"], "supports")
        # supports not under-predicted -> disabled
        self.assertFalse(info["enabled"])


class Cli(unittest.TestCase):
    def test_cli_target_refutes(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            for r in _rows(_mixed_refutes()):
                fh.write(json.dumps(r) + "\n")
        pr = subprocess.run([sys.executable, TOOL, "--probs", p, "--trigger", "0.30",
                             "--target-class", "refutes"], capture_output=True, text=True)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        rep = json.loads(pr.stdout)
        self.assertEqual(rep["target_class"], "refutes")
        self.assertTrue(rep["enabled"])


if __name__ == "__main__":
    unittest.main()
