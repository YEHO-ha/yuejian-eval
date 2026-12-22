"""Property-style invariants for the audit queue (review finding r190: denominator bug).

The bug that shipped: total_err was accumulated only over rows that tripped a rule,
so err_recall_in_queue = queued_err / (errors among flagged) -> inflated (e.g. .9292
instead of the true ~.23 over all errors). These tests pin the accounting.
"""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402

LAB = ["supports", "refutes", "insufficient"]


def make(items):
    """items: list of (id, gold, pred, conf, claim, evidence)"""
    probs, data = [], []
    for i, gold, pred, conf, claim, ev in items:
        rest = (1.0 - conf) / 2
        p = {pred: conf, **{k: rest for k in LAB if k != pred}}
        probs.append({"id": i, "gold": gold, "order": LAB, "probs": [p[k] for k in LAB]})
        data.append({"id": i, "claim": claim, "evidence": ev, "gold": gold})
    return probs, data


class QueueAccountingTest(unittest.TestCase):
    def test_denominator_is_all_errors_not_flagged_errors(self):
        # one flagged+lowconf error, and three errors that never trip a rule
        items = [
            ("a", "refutes", "supports", 0.55, "他不是醫生也不是老師", "他是醫生"),
            ("b", "refutes", "supports", 0.99, "甲是乙", "丙是丁"),
            ("c", "supports", "refutes", 0.99, "戊是己", "庚是辛"),
            ("d", "refutes", "supports", 0.60, "壬是癸", "子丑寅卯"),
            ("e", "supports", "supports", 0.99, "好天氣", "今天天氣好"),
        ]
        probs, data = make(items)
        st = sp.conflict_queue(probs, data)["stats"]
        self.assertEqual(st["n"], 5)
        self.assertEqual(st["known"], 5)
        self.assertEqual(st["total_err_n"], 4)          # a,b,c,d wrong
        self.assertLessEqual(st["err_recall_in_queue"], st["lowconf_err_recall"] + 1e-9)

    def test_queue_subset_of_lowconf_and_recall_monotone(self):
        rnd = random.Random(17)
        items = []
        for k in range(200):
            gold = rnd.choice(LAB)
            pred = rnd.choice(LAB)
            conf = round(rnd.uniform(0.34, 1.0), 3)
            claim = rnd.choice(["他不是醫生也不是老師", "甲是乙", "人口是100萬"])
            ev = rnd.choice(["他是醫生", "丙是丁", "人口是200萬"])
            items.append(("id%d" % k, gold, pred, conf, claim, ev))
        probs, data = make(items)
        strict = sp.conflict_queue(probs, data, conf_min=0.9)["stats"]
        loose = sp.conflict_queue(probs, data, conf_min=1.01)["stats"]  # conf_min>1 keeps every row
        self.assertLessEqual(strict["queue_n"], loose["queue_n"])
        self.assertLessEqual(strict["err_recall_in_queue"], strict["lowconf_err_recall"] + 1e-9)
        self.assertLessEqual(strict["err_recall_in_queue"], strict["flagged_recall"] + 1e-9)
        self.assertLessEqual(strict["flagged_recall"], 1.0)

    def test_unknown_rows_are_not_errors(self):
        probs = [{"id": "a", "order": LAB, "probs": [0.9, 0.05, 0.05]},
                 {"id": "zz", "gold": "refutes", "order": LAB, "probs": [0.9, 0.05, 0.05]}]
        data = [{"id": "a", "claim": "他不是醫生也不是老師", "evidence": "他是醫生", "gold": "supports"}]
        st = sp.conflict_queue(probs, data)["stats"]
        self.assertEqual(st["n"], 2)
        self.assertEqual(st["known"], 1)
        self.assertEqual(st["unknown"], 1)
        self.assertEqual(st["total_err_n"], 0)

    def test_all_rates_bounded(self):
        rnd = random.Random(29)
        items = [("i%d" % k, rnd.choice(LAB), rnd.choice(LAB), rnd.uniform(0.34, 1.0),
                  "他不是醫生也不是老師", "他是醫生") for k in range(50)]
        probs, data = make(items)
        st = sp.conflict_queue(probs, data)["stats"]
        for k in ("queue_rate", "total_err_rate", "flagged_recall", "lowconf_err_recall"):
            v = st[k]
            self.assertTrue(v is None or 0.0 <= v <= 1.0, (k, v))


if __name__ == "__main__":
    unittest.main()
