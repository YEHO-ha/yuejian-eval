"""External holdout test: the whole span service chain on 1,000 rows that were never used to build anything.

`examples/num_slot/pool_holdout_1k.jsonl` is the first 1,000 rows of yue_fix_pool_eval (8,000 rows) - a pool with ZERO
id overlap and ZERO split_group overlap with yue_test (800) and yue_misattr (870). It was never inspected before this
round: the record selector, the numeric rule and the A-L0.10 character model all arrived from earlier rounds, so this is
an out-of-sample check of the assembled chain, not a tuning set.

Measured (1,000 rows, 525 positives):

    A-L0.10 model, thr .5      char F1 .9950 | clean-row FA 0.0000 | row detection .9981
    numeric rule (after select) char F1 .7232 | precision 1.0000 | recall .5665 | FA 0.0000
    rule_then_model gate .95    char F1 .9801  <-- WORSE than the model alone

That last row is why the shipped config uses `model_only` for version_check: the rule can only mark the digits, while the
gold spans are token-expanded, so putting the rule first costs ~1.5 F1 points on this sub-task even though its precision
is perfect. Full 8,000-row run (not shipped, it is 6 MB): model F1 .9960 / FA 0.0000, rule P 1.0000 / R .5830,
rule_then_model .9736.

CAVEAT: same generator family (d40k_v4_yue). Zero overlap with the eval sets, but not a new domain and not natural
Cantonese - a distribution shift test, not a generalisation proof.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import span_service as ss  # noqa: E402
import record_select as rs  # noqa: E402

POOL = os.path.join(HERE, "examples", "num_slot", "pool_holdout_1k.jsonl")


class PoolHoldoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = ss.load(POOL)

    def test_fixture_is_the_external_slice(self):
        self.assertEqual(len(self.rows), 1000)
        self.assertEqual(sum(1 for r in self.rows if r["gold_spans"]), 525)
        ids = set(r["id"] for r in self.rows)
        for other in ("chars_yue_test_800.jsonl", "chars_yue_mis_870.jsonl"):
            p = os.path.join(HERE, "examples", "num_slot", other)
            if os.path.exists(p):
                self.assertFalse(ids & set(r["id"] for r in ss.load(p)), other)

    def test_the_model_holds_up_out_of_sample(self):
        v = ss.audit_task(self.rows, {"policy": "model_only", "thr": 0.5})
        self.assertGreaterEqual(v["f1"], 0.99)
        self.assertEqual(v["row_false_alarm_neg"], 0.0)      # zero false alarms on 475 clean rows
        self.assertGreaterEqual(v["row_detect_pos"], 0.99)

    def test_the_rule_is_precise_but_only_sees_the_numeric_share(self):
        v = ss.audit_task(self.rows, {"policy": "rule_only"})
        self.assertEqual(v["precision"], 1.0)
        self.assertEqual(v["row_false_alarm_neg"], 0.0)
        self.assertLess(v["recall"], 0.7)                    # only numeric changes are catchable

    def test_rule_first_hurts_on_this_subtask_which_is_why_the_config_says_model_only(self):
        model = ss.audit_task(self.rows, {"policy": "model_only", "thr": 0.5})
        rtm = ss.audit_task(self.rows, {"policy": "rule_then_model", "gate": 0.95, "thr": 0.5})
        self.assertLess(rtm["f1"], model["f1"])
        cfg = ss.load_config(os.path.join(HERE, "examples", "service_configs_span_tasks.json"))
        self.assertEqual(cfg["tasks"]["version_check"]["policy"], "model_only")

    def test_selector_is_perfect_on_unseen_rows(self):
        rep = rs.audit(self.rows)
        self.assertEqual((rep["coverage"], rep["agreement"]), (1.0, 1.0))
        self.assertGreater(rep["mean_diff_f1_selected"], 0.75)
        self.assertLess(rep["mean_diff_f1_alternative"], 0.05)


if __name__ == "__main__":
    unittest.main()
