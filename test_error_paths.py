"""Error-path / boundary hardening across the calibration & diagnostic tools."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import calib_check as cc  # noqa: E402
import service_preflight as sp  # noqa: E402
import threshold_transfer as tt  # noqa: E402
import lang_report as lr  # noqa: E402

LABELS = ("supports", "refutes", "insufficient")


def rows(n, conf, gold, pred):
    out = []
    for i in range(n):
        rest = (1.0 - conf) / 2
        probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
                 "insufficient": [rest, rest, conf]}[pred]
        out.append({"id": str(i), "gold": gold, "order": list(LABELS), "probs": probs})
    return out


class ErrorPathTest(unittest.TestCase):
    def test_preflight_empty_config_is_fail_closed(self):
        rep = sp.run([])
        self.assertFalse(rep["all_pass"])
        self.assertEqual(rep["scenarios"], {})
        self.assertIn("note", rep)

    def test_preflight_tiny_n_fails_min_n(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "p.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                for r in rows(3, 0.99, "supports", "supports"):
                    fh.write(json.dumps(r) + "\n")
            sc = sp.evaluate_scenario("tiny", p, conf=0.9, margin=0.5, min_acc=0.90, min_coverage=0.0, min_n=5)
            self.assertFalse(sc["gate_ok"])

    def test_calib_check_impossible_rule_does_not_ship(self):
        rep = cc.evaluate(rows(40, 0.95, "supports", "supports"), min_acc=1.01, min_coverage=0.2)
        self.assertFalse(rep["ship"])

    def test_threshold_fit_impossible_returns_none(self):
        tau = tt.fit_tau(rows(30, 0.6, "supports", "supports"), min_acc=1.01, min_coverage=0.2)
        self.assertIsNone(tau)

    def test_lang_report_no_shared_ids_raises(self):
        a = rows(10, 0.9, "supports", "supports")
        b = rows(10, 0.9, "refutes", "refutes")
        for r in b:
            r["id"] = "x" + r["id"]
        with self.assertRaises(ValueError):
            lr.build("A", a, "B", b)

    def test_lang_report_single_class_ok(self):
        a = rows(20, 0.95, "supports", "supports")
        b = rows(20, 0.95, "supports", "supports")
        rep = lr.build("A", a, "B", b, min_acc=0.9, min_coverage=0.0)
        self.assertEqual(rep["a"]["acc"], 1.0)
        self.assertEqual(rep["shift"]["delta_pp"], 0.0)


if __name__ == "__main__":
    unittest.main()
