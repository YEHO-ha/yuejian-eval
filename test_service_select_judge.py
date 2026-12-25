"""Tests for tools/service_select_judge.py (two-stage select-then-judge report, ML-free)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import service_select_judge as ssj  # noqa: E402
import rel_evid_stress as R  # noqa: E402
import span_evid_stress as S  # noqa: E402


class TestReportBuild(unittest.TestCase):
    def test_build_report_both_tasks(self):
        rel = R.synthetic_demo(n=8, seed=1, n_distract=3)
        span = S.synthetic_demo(n=8, seed=1, n_distract=3)
        rep = ssj.build_report(rel, span, [1, 2, 4])
        self.assertIn("relation", rep["tasks"])
        self.assertIn("localization", rep["tasks"])
        self.assertIn("curve", rep["tasks"]["relation"])
        self.assertIn("4", rep["tasks"]["localization"]["curve"])

    def test_render_html_has_svg_and_sections(self):
        rel = R.synthetic_demo(n=8, seed=1, n_distract=3)
        span = S.synthetic_demo(n=8, seed=1, n_distract=3)
        rep = ssj.build_report(rel, span, [1, 2, 4])
        doc = ssj.render_html(rep)
        self.assertIn("<!DOCTYPE html>", doc)
        self.assertIn("<svg", doc)
        self.assertIn("polyline", doc)
        self.assertIn("关系判断", doc)
        self.assertIn("字符定位", doc)
        self.assertIn("先选证据", doc)
        # numbers rendered (oracle/selected present)
        self.assertIn("oracle", doc)
        self.assertIn("selected", doc)

    def test_render_html_no_raw_text(self):
        # report only holds aggregate numbers; a demo claim string must NOT appear in HTML
        rel = R.synthetic_demo(n=4, seed=5, n_distract=2)
        rep = ssj.build_report(rel, None, [1, 2])
        doc = ssj.render_html(rep)
        self.assertNotIn(rel[0]["claim"], doc)


class TestExternalSelector(unittest.TestCase):
    def test_external_selector_arm_equals_coverage_when_scores_are_coverage(self):
        rel = R.synthetic_demo(n=8, seed=1, n_distract=3)
        table = {str(r["id"]): [R.coverage(r["claim"], c["text"]) for c in r["candidates"]] for r in rel}
        rep = ssj.build_report(rel, None, [1, 2, 4], rel_selectors=[("rerankX", table)])
        self.assertEqual(rep.get("rel_extra"), ["rerankX"])
        ck = rep["tasks"]["relation"]["curve"]
        for K in ("1", "2", "4"):
            self.assertIn("ext_sel_rerankX", ck[K])
            self.assertIn("ext_selacc_rerankX", ck[K])
            # injected scores == coverage => external selector_acc must equal the coverage baseline exactly
            self.assertAlmostEqual(ck[K]["ext_selacc_rerankX"], ck[K]["selector_acc"], places=4)
        doc = ssj.render_html(rep)
        self.assertIn("sel:rerankX", doc)          # extra series rendered in legend/svg
        self.assertIn("外部选择器", doc)            # verdict/extra note present

    def test_selector_summary_and_render(self):
        rel = R.synthetic_demo(n=8, seed=1, n_distract=3)
        table = {str(r["id"]): [R.coverage(r["claim"], c["text"]) for c in r["candidates"]] for r in rel}
        rep = ssj.build_report(rel, None, [1, 2, 4], rel_selectors=[("rr", table)])
        s = ssj.selector_summary(rep)
        self.assertEqual(s["K"], 4)
        self.assertEqual(len(s["rows"]), 2)                 # coverage + rr
        self.assertEqual(s["rows"][0]["selector"], "coverage")
        # injected == coverage => gain over coverage must be ~0
        self.assertAlmostEqual(s["rows"][1]["gain_vs_coverage"], 0.0, places=4)
        doc = ssj.render_html(rep)
        self.assertIn("选择器对比小结", doc)


class TestCli(unittest.TestCase):
    def test_cli_demo_writes_html(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "r.html")
            p = subprocess.run([sys.executable, os.path.join(HERE, "tools", "service_select_judge.py"),
                                "--demo", "--K", "1,2,4", "--out", out], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(os.path.exists(out))
            with open(out, encoding="utf-8") as f:
                doc = f.read()
            self.assertIn("<svg", doc)
            meta = json.loads(p.stdout)
            self.assertEqual(set(meta["tasks"]), {"relation", "localization"})


if __name__ == "__main__":
    unittest.main()
