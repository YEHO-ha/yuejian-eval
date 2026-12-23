"""service_preflight: gate scenarios on their own calibration; exit non-zero on failures."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import service_preflight as sp  # noqa: E402

CANTO = os.path.join(HERE, "examples", "canto_legal", "canto_test360_probs.jsonl")


def _write_rows(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def _rows(n, conf, gold, pred):
    out = []
    for i in range(n):
        rest = (1.0 - conf) / 2
        probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
                 "insufficient": [rest, rest, conf]}[pred]
        out.append({"id": str(i), "gold": gold, "order": ["supports", "refutes", "insufficient"], "probs": probs})
    return out


class PreflightTest(unittest.TestCase):
    def test_gate_pass_on_strong_scenario(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "s.jsonl")
            _write_rows(p, _rows(60, 0.95, "supports", "supports"))
            v = sp.evaluate_scenario("s", p, conf=0.9, margin=0.5, min_acc=0.90, min_coverage=0.2)
            self.assertTrue(v["gate_ok"])
            self.assertGreaterEqual(v["configured"]["auto_acc"], 0.90)

    def test_gate_fail_on_weak_scenario(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "w.jsonl")
            _write_rows(p, _rows(60, 0.95, "refutes", "supports"))
            v = sp.evaluate_scenario("w", p, min_acc=0.90, min_coverage=0.2)
            self.assertFalse(v["gate_ok"])

    def test_run_all_pass_flag_and_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            good = os.path.join(td, "g.jsonl")
            bad = os.path.join(td, "b.jsonl")
            _write_rows(good, _rows(60, 0.95, "supports", "supports"))
            _write_rows(bad, _rows(60, 0.95, "refutes", "supports"))
            rep = sp.run([("g", good, 0.9, 0.5), ("b", bad, 0.9, 0.5)], min_acc=0.90, min_coverage=0.2)
            self.assertFalse(rep["all_pass"])
            # CLI exits non-zero when a scenario fails, 0 with --allow-fail
            self.assertEqual(sp.main(["--probs", "g=" + good, "--probs", "b=" + bad,
                                      "--min-acc", "0.90", "--min-coverage", "0.2"]), 1)
            self.assertEqual(sp.main(["--probs", "g=" + good, "--probs", "b=" + bad,
                                      "--min-acc", "0.90", "--min-coverage", "0.2", "--allow-fail"]), 0)

    def test_config_driven_preflight(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "s.jsonl")
            _write_rows(p, _rows(60, 0.95, "supports", "supports"))
            cfg = os.path.join(td, "cfg.json")
            with open(cfg, "w", encoding="utf-8") as fh:
                json.dump({"scenarios": {"s": {"probs": "s.jsonl", "conf": 0.9, "margin": 0.5}}}, fh)
            out = os.path.join(td, "pre.json")
            rc = sp.main(["--config", cfg, "--min-acc", "0.90", "--min-coverage", "0.2", "--out", out])
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertTrue(d["all_pass"])
            self.assertIn("s", d["scenarios"])

    def test_real_fixture_gate_reports(self):
        if not os.path.exists(CANTO):
            self.skipTest("fixture missing")
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "pre.json")
            rc = sp.main(["--probs", "canto360=" + CANTO, "--min-acc", "0.60", "--min-coverage", "0.2", "--out", out])
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertEqual(d["scenarios"]["canto360"]["n"], 360)


    def test_packaged_preflight_demo_all_pass_085(self):
        cfg = os.path.join(HERE, "tools", "data", "preflight_demo.json")
        if not os.path.exists(cfg):
            self.skipTest("packaged demo missing")
        rep = sp.run(sp._scenarios_from_config(cfg), min_acc=0.85, min_coverage=0.20)
        self.assertTrue(rep["all_pass"], rep["scenarios"])

    def test_packaged_preflight_demo_fails_090(self):
        cfg = os.path.join(HERE, "tools", "data", "preflight_demo.json")
        if not os.path.exists(cfg):
            self.skipTest("packaged demo missing")
        rep = sp.run(sp._scenarios_from_config(cfg), min_acc=0.90, min_coverage=0.20)
        self.assertFalse(rep["all_pass"])


if __name__ == "__main__":
    unittest.main()
