"""The packaged one-command demo: fixtures ship inside the package, so no clone and no network are needed."""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import demo as demo_mod  # noqa: E402


class DemoTest(unittest.TestCase):
    def test_all_fixtures_ship_with_the_package(self):
        paths = demo_mod.fixture_paths()
        for name in ("examples.jsonl", "demo-a.jsonl", "demo-b.jsonl", "edits.json", "stress_pairs.jsonl"):
            self.assertIn(name, paths, "missing packaged fixture %s" % name)
            self.assertTrue(os.path.exists(paths[name]))

    def test_demo_runs_and_reproduces_the_documented_story(self):
        with tempfile.TemporaryDirectory() as td:
            summary = demo_mod.run_demo(td)
            self.assertEqual(summary["n_samples"], 36)
            # the fixture is built so both runs score the same while one row is fixed and one regressed
            self.assertEqual(summary["accuracy_a"], summary["accuracy_b"])
            self.assertEqual((summary["fixed"], summary["broke"]), (1, 1))
            self.assertTrue(os.path.exists(summary["html"]))
            with io.open(summary["html"], encoding="utf-8", errors="replace") as fh:
                html = fh.read()
            self.assertIn("<html", html.lower())
            self.assertGreater(len(html), 5000)

    def test_demo_can_be_rerun_into_the_same_directory(self):
        with tempfile.TemporaryDirectory() as td:
            first = demo_mod.run_demo(td)
            second = demo_mod.run_demo(td)  # the CLI refuses to overwrite, so demo must clear its own report
            self.assertEqual(first["html"], second["html"])
            self.assertTrue(os.path.exists(second["html"]))


if __name__ == "__main__":
    unittest.main()
