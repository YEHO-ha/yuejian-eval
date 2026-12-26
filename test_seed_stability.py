# -*- coding: utf-8 -*-
import json, os, sys, tempfile, subprocess
import unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import seed_stability as ss  # noqa: E402
TOOL = os.path.join(HERE, "tools", "seed_stability.py")


class T(unittest.TestCase):
    def test_unstable_when_signs_disagree(self):
        # the real r498 deltas -> unstable
        r = ss.check([0.0064, -0.0288, -0.0078])
        self.assertEqual(r["n"], 3)
        self.assertEqual(r["verdict"], "unstable")
        self.assertFalse(r["all_positive"])

    def test_stable_positive(self):
        r = ss.check([0.02, 0.031, 0.025])
        self.assertEqual(r["verdict"], "stable_positive")
        self.assertGreater(r["ci95"][0], 0)

    def test_insufficient_seeds(self):
        r = ss.check([0.05])
        self.assertEqual(r["verdict"], "insufficient_seeds")

    def test_cli_exit1_on_unstable(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "in.json")
        open(p, "w", encoding="utf-8").write(json.dumps(
            {"metrics": [{"name": "dilution_delta", "seeds": [0.0064, -0.0288, -0.0078]}]}))
        pr = subprocess.run([sys.executable, TOOL, "--in", p], capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
        self.assertEqual(pr.returncode, 1)
        rep = json.loads(pr.stdout)
        self.assertIn("dilution_delta", rep["summary"]["unstable_or_thin"])

    def test_cli_exit0_on_stable(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "in.json")
        open(p, "w", encoding="utf-8").write(json.dumps({"m": [0.02, 0.03, 0.025]}))
        pr = subprocess.run([sys.executable, TOOL, "--in", p], capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
        self.assertEqual(pr.returncode, 0, pr.stdout)


if __name__ == "__main__":
    unittest.main()
