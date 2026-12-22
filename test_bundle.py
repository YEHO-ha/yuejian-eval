"""bundle: one command, one offline folder, numbers that agree by construction."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import bundle as bd  # noqa: E402

PROBS = os.path.join(HERE, "examples", "stress_tasks", "probs600.jsonl")
META = os.path.join(HERE, "examples", "stress_tasks", "task_pairs_600.jsonl")


class BundleTest(unittest.TestCase):
    def test_bundle_writes_every_page_and_reports_both_denominators(self):
        if not os.path.exists(PROBS):
            self.skipTest("fixtures missing")
        with tempfile.TemporaryDirectory() as td:
            out = bd.build_bundle(PROBS, td, meta_path=META)
            for name in ("index.html", "review_pack.html", "review_pack.json",
                         "scenario_sheet.html", "scenario_sheet.json", "pipeline.json"):
                self.assertTrue(os.path.exists(os.path.join(td, name)), name)
            self.assertEqual(out["n"], 600)
            self.assertAlmostEqual(out["coverage"], 0.35, places=3)          # includes abstentions
            self.assertAlmostEqual(out["sheet_coverage"], 0.2733, places=3)  # excludes them
            self.assertLess(out["sheet_coverage"], out["coverage"])

    def test_all_pages_are_offline_and_link_to_each_other(self):
        if not os.path.exists(PROBS):
            self.skipTest("fixtures missing")
        with tempfile.TemporaryDirectory() as td:
            bd.build_bundle(PROBS, td, meta_path=META)
            idx = open(os.path.join(td, "index.html"), encoding="utf-8").read()
            self.assertNotIn("<script", idx)
            self.assertIn("review_pack.html", idx)
            self.assertIn("scenario_sheet.html", idx)
            self.assertIn("复现命令", idx)
            for page in ("review_pack.html", "scenario_sheet.html"):
                body = open(os.path.join(td, page), encoding="utf-8").read()
                self.assertNotIn("http://", body)
                self.assertNotIn("https://", body)

    def test_unverified_list_travels_with_the_bundle(self):
        if not os.path.exists(PROBS):
            self.skipTest("fixtures missing")
        with tempfile.TemporaryDirectory() as td:
            bd.build_bundle(PROBS, td)
            pack = json.load(open(os.path.join(td, "review_pack.json"), encoding="utf-8"))
            self.assertGreaterEqual(len(pack["unverified"]), 6)
            self.assertGreaterEqual(len(pack["falsified_mechanisms"]), 9)
            idx = open(os.path.join(td, "index.html"), encoding="utf-8").read()
            self.assertIn("未达成清单条数", idx)

    def test_cli_flag_produces_the_same_folder(self):
        if not os.path.exists(PROBS):
            self.skipTest("fixtures missing")
        import service_pipeline as sp
        with tempfile.TemporaryDirectory() as td:
            rc = sp.main(["--probs", PROBS, "--meta", META, "--bundle", td])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(os.path.join(td, "index.html")))
            rep = json.load(open(os.path.join(td, "pipeline.json"), encoding="utf-8"))
            self.assertEqual(rep["n"], 600)

    def test_bundle_needs_probs(self):
        import service_pipeline as sp
        with self.assertRaises(SystemExit):
            sp.main(["--bundle", tempfile.mkdtemp()])


if __name__ == "__main__":
    unittest.main()
