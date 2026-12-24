"""Tests for tools/span_service.py (per-sub-task span policies) on the two real Cantonese span fixtures.

Fixtures:
  examples/num_slot/chars_yue_mis_870.jsonl   870 rows, numeric misattribution, L27 3-seed char scores, evidence = the
                                             single record the answer should match
  examples/num_slot/chars_yue_test_800.jsonl  800 rows, version check, A-L0.10 3-seed char scores, evidence = the
                                             applicable record selected out of a multi-version context
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import span_service as ss  # noqa: E402

MIS = os.path.join(HERE, "examples", "num_slot", "chars_yue_mis_870.jsonl")
VER = os.path.join(HERE, "examples", "num_slot", "chars_yue_test_800.jsonl")
CFG = os.path.join(HERE, "examples", "service_configs_span_tasks.json")


class ConfigTest(unittest.TestCase):
    def test_rejects_unknown_policy_and_missing_scores(self):
        with self.assertRaises(ValueError):
            ss.validate_config({"tasks": {"a": {"policy": "magic"}}})
        with self.assertRaises(ValueError):
            ss.validate_config({"tasks": {"a": {"policy": "model_only"}}})
        with self.assertRaises(ValueError):
            ss.validate_config({"tasks": {}})
        with self.assertRaises(ValueError):
            ss.validate_config({"tasks": {"a": {"policy": "rule_only", "gate": 1.5}}})

    def test_shipped_config_is_valid_and_declares_two_tasks(self):
        cfg = ss.load_config(CFG)
        tasks = ss.validate_config(cfg)
        self.assertEqual(sorted(tasks), ["num_misattr", "version_check"])
        self.assertEqual(tasks["num_misattr"]["policy"], "rule_then_model")
        self.assertEqual(tasks["version_check"]["policy"], "model_only")

    def test_missing_rows_for_a_declared_task_is_an_error(self):
        cfg = ss.load_config(CFG)
        with self.assertRaises(ValueError):
            ss.audit_all(cfg, {"num_misattr": []})


class PolicyIsolationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mis = ss.load(MIS)
        cls.ver = ss.load(VER)

    def test_rule_policy_scores_near_ceiling_on_numeric_misattribution(self):
        rep = ss.audit_task(self.mis, {"policy": "rule_only"})
        self.assertGreaterEqual(rep["f1"], 0.99)
        self.assertEqual(rep["row_false_alarm_neg"], 0.0)

    def test_model_only_policy_inherits_the_false_alarm_rate_on_misattribution(self):
        # the number that makes the rule the primary detector: the model alone fires on most clean rows
        rep = ss.audit_task(self.mis, {"policy": "model_only", "scores": MIS, "thr": 0.5})
        self.assertLess(rep["f1"], 0.75)
        self.assertGreater(rep["row_false_alarm_neg"], 0.5)

    def test_model_policy_scores_near_ceiling_on_version_check(self):
        rep = ss.audit_task(self.ver, {"policy": "model_only", "scores": VER, "thr": 0.5})
        self.assertGreaterEqual(rep["f1"], 0.99)
        self.assertEqual(rep["row_false_alarm_neg"], 0.0)

    def test_rule_policy_is_nearly_useless_on_version_check_but_never_wrong(self):
        # the rule's recall there is limited to the numeric share of changes; its precision stays perfect
        rep = ss.audit_task(self.ver, {"policy": "rule_only"})
        self.assertLess(rep["recall"], 0.5)
        self.assertEqual(rep["row_false_alarm_neg"], 0.0)
        self.assertAlmostEqual(rep["precision"], 1.0, places=4)

    def test_gated_route_equals_the_rule_when_the_model_adds_nothing_safe(self):
        rep = ss.audit_task(self.mis, {"policy": "rule_then_model", "scores": MIS, "gate": 0.95, "thr": 0.5})
        rule = ss.audit_task(self.mis, {"policy": "rule_only"})
        self.assertEqual(rep["sources"]["model"], 0)
        self.assertAlmostEqual(rep["f1"], rule["f1"], places=4)


class ServiceAuditTest(unittest.TestCase):
    def test_two_task_audit_and_cli(self):
        cfg = ss.load_config(CFG)
        rep = ss.audit_all(cfg, {"num_misattr": ss.load(MIS), "version_check": ss.load(VER)})
        self.assertEqual(rep["n_tasks"], 2)
        self.assertGreaterEqual(rep["tasks"]["num_misattr"]["f1"], 0.99)
        self.assertGreaterEqual(rep["tasks"]["version_check"]["f1"], 0.99)
        self.assertEqual(rep["tasks"]["version_check"]["row_false_alarm_neg"], 0.0)
        self.assertGreaterEqual(rep["macro"]["f1"], 0.99)
        self.assertLessEqual(rep["macro"]["row_false_alarm_neg"], 0.01)

        with tempfile.TemporaryDirectory() as td:
            js = os.path.join(td, "r.json")
            html = os.path.join(td, "r.html")
            pd = os.path.join(td, "preds")
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "span_service.py"),
                                   "--config", CFG, "--rows", "num_misattr=" + MIS,
                                   "--rows", "version_check=" + VER,
                                   "--json-out", js, "--out", html, "--pred-out-dir", pd],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
            rep2 = json.load(open(js, encoding="utf-8"))
            self.assertGreaterEqual(rep2["macro"]["f1"], 0.99)
            files = sorted(os.listdir(pd))
            self.assertEqual(files, ["num_misattr.pred.jsonl", "version_check.pred.jsonl"])
            mis_preds = [json.loads(l) for l in open(os.path.join(pd, "num_misattr.pred.jsonl"), encoding="utf-8")]
            self.assertEqual(len(mis_preds), 870)
            self.assertEqual(sum(1 for p in mis_preds if p["spans"]), 435)
            self.assertTrue(all("source" in p for p in mis_preds))
            self.assertIn("span service", open(html, encoding="utf-8").read().lower())


POOL = os.path.join(HERE, "examples", "num_slot", "pool_holdout_1k.jsonl")


class OperatingCurveTest(unittest.TestCase):
    """Operator view on the external 1,000-row slice: at each threshold, how much is auto-flagged vs auto-cleaned, and
    what does treating silence as "no contradiction" actually cost."""

    @classmethod
    def setUpClass(cls):
        cls.rows = ss.load(POOL)
        cls.curve = ss.route_curve(cls.rows, {"policy": "model_only", "thr": 0.5})

    def test_curve_is_monotone_and_false_flags_stay_zero(self):
        detect = [c["detect"] for c in self.curve]
        self.assertEqual(detect, sorted(detect, reverse=True))
        for c in self.curve:
            self.assertEqual(c["false_flag_share_of_clean"], 0.0, c["thr"])
            self.assertGreaterEqual(c["detect"], 0.98, c["thr"])
            self.assertAlmostEqual(c["flagged_share"] + c["auto_clean_share"], 1.0, places=4)

    def test_auto_clean_miss_is_the_honest_error_of_silence(self):
        for c in self.curve:
            self.assertAlmostEqual(c["auto_clean_miss"], 1.0 - c["detect"], places=4)
        self.assertLess(self.curve[0]["auto_clean_miss"], 0.01)   # thr .5 misses <1% of positives

    def test_decisions_cover_every_row_and_carry_provenance(self):
        dec = ss.decisions(self.rows, {"policy": "model_only", "thr": 0.5}, "version_check")
        self.assertEqual(len(dec), 1000)
        self.assertEqual(sum(1 for d in dec if d["decision"] == "flagged"), 524)
        self.assertTrue(all(d["task"] == "version_check" and d["source"] in ("rule", "model", "none") for d in dec))
        self.assertTrue(all(d["spans_text"] for d in dec if d["decision"] == "flagged"))

    def test_cli_curve_and_decisions_csv(self):
        with tempfile.TemporaryDirectory() as td:
            js = os.path.join(td, "r.json")
            csvp = os.path.join(td, "dec.csv")
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "span_service.py"),
                                   "--config", CFG, "--rows", "version_check=" + POOL, "--allow-partial",
                                   "--curve", "--decisions-out", csvp, "--json-out", js],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1200:])
            rep = json.load(open(js, encoding="utf-8"))
            self.assertEqual(rep["n_tasks"], 1)
            self.assertEqual(len(rep["curve"]["version_check"]), 6)
            lines = open(csvp, encoding="utf-8").read().strip().splitlines()
            self.assertEqual(len(lines), 1001)
            self.assertTrue(lines[0].startswith("task,id,decision,source"))


if __name__ == "__main__":
    unittest.main()
