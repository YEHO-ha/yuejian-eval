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


if __name__ == "__main__":
    unittest.main()
