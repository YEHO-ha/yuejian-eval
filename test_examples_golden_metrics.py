# -*- coding: utf-8 -*-
"""Permanent regression: run examples/workbench_all/check_metrics.py and assert the
cross-example GOLDEN NUMERIC snapshot still matches the examples' real output artifacts.
Any silent drift in a key example number fails this test. Complements golden.json (set guard)."""
import os, sys, subprocess, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "examples", "workbench_all", "check_metrics.py")


class GoldenMetrics(unittest.TestCase):
    def test_check_metrics_passes(self):
        self.assertTrue(os.path.exists(CHECK), CHECK)
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        pr = subprocess.run([sys.executable, CHECK], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", cwd=HERE, env=env)
        self.assertEqual(pr.returncode, 0, "check_metrics failed:\n%s\n%s" % (pr.stdout, pr.stderr))
        self.assertIn("CHECK_PASS", pr.stdout)
        self.assertIn("5 examples", pr.stdout)


if __name__ == "__main__":
    unittest.main()
