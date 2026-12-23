"""Showcase scorecard builder tests. Run: python -m unittest test_showcase."""
import unittest

from tools.build_showcase import build_html, pct


def fixtures():
    results = {
        "v4": {"dev_yue": {"macro_f1": 0.902}, "zh_transfer": {"macro_f1": 0.895},
               "stress": {"stress_acc": 0.9091, "hold_acc": 0.7662}},
        "v5": {"dev_yue": {"macro_f1": 0.8943}, "zh_transfer": {"macro_f1": 0.8883},
               "stress": {"stress_acc": 0.9481, "hold_acc": 0.7922}},
    }
    calib = {
        "v4": {"yue_dev": {"ece": 0.0284, "selective_by_confidence": {"0.5": 0.9861}},
               "zh_dev": {"ece": 0.0413}},
        "v5": {"yue_dev": {"ece": 0.0384, "selective_by_confidence": {"0.5": 1.0}},
               "zh_dev": {"ece": 0.0462}},
    }
    return results, calib


class ShowcaseTests(unittest.TestCase):
    def test_build_html(self):
        results, calib = fixtures()
        doc = build_html(results, calib)
        self.assertIn("v4", doc)
        self.assertIn("v5", doc)
        self.assertIn("90.2%", doc)          # v4 dev macro
        self.assertIn("94.8%", doc)          # v5 stress
        self.assertIn("0.028", doc)          # v4 ECE
        self.assertIn("粤语正式合格=0", doc)  # boundary present

    def test_missing_calib_ok(self):
        results, _ = fixtures()
        doc = build_html(results)
        self.assertIn("v4", doc)

    def test_build_html_with_ensemble(self):
        results, calib = fixtures()
        ensemble = {"yue_dev": {"ensemble": {"macro_f1": 0.9228, "ece": 0.0278, "sel50": 1.0}},
                    "zh_dev": {"ensemble": {"macro_f1": 0.9056, "ece": 0.0234}}}
        stress_ens = {"stress_acc": 0.9091, "hold_acc": 0.7922}
        doc = build_html(results, calib, ensemble=ensemble, stress_ensemble=stress_ens)
        self.assertIn("ensemble", doc)
        self.assertIn("92.3%", doc)   # ensemble yue macro

    def test_pct(self):
        self.assertEqual(pct(0.902), "90.2%")
        self.assertEqual(pct(None), "—")

    def test_generic_scorecard_two_models(self):
        from tools.build_showcase import build_generic_spec
        from tools.report_html import render_report
        LAB = ["supports", "refutes", "insufficient"]

        def rows(specs):
            return [{"id": i, "gold": g, "order": LAB, "probs": p} for i, g, p in specs]

        a = rows([("1", "supports", [.9, .05, .05]), ("2", "refutes", [.1, .8, .1]),
                  ("3", "supports", [.2, .7, .1])])   # item 3 wrong
        b = rows([("1", "supports", [.9, .05, .05]), ("2", "refutes", [.1, .8, .1]),
                  ("3", "supports", [.8, .1, .1])])    # all right
        data = [{"id": "1", "domain": "X"}, {"id": "2", "domain": "Y"}, {"id": "3", "domain": "X"}]
        spec = build_generic_spec({"gA": a, "gB": b}, data, by="domain")
        doc = render_report(spec)
        self.assertIn("gA", doc)
        self.assertIn("gB", doc)
        self.assertIn("acc 95% CI", doc)           # CI column present
        self.assertIn("按 domain", doc)             # per-domain table present
        self.assertNotIn("http://", doc)
        self.assertNotIn("https://", doc)

    def test_generic_no_gold_graceful(self):
        from tools.build_showcase import build_generic_spec
        spec = build_generic_spec({"m": [{"id": "1", "order": ["supports", "refutes", "insufficient"],
                                          "probs": [.9, .05, .05]}]})
        rows = spec["blocks"][1]["rows"]            # absolute-metrics table
        self.assertEqual(rows[0][2], "—")           # accuracy unavailable without gold
        self.assertEqual(rows[0][3], "—")           # CI dash


if __name__ == "__main__":
    unittest.main()
