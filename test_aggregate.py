import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import aggregate as ag  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def item(group, probs, gold=None):
    r = {"id": "x", "label_group": group, "order": ORDER, "probs": probs}
    if gold:
        r["gold"] = gold
    return r


class AggregateTest(unittest.TestCase):
    def test_mean_pool(self):
        items = [item("c1", [0.6, 0.2, 0.2]), item("c1", [0.2, 0.6, 0.2])]
        order, probs = ag.pool(items, "mean")
        self.assertEqual(order, list(ORDER))
        self.assertAlmostEqual(sum(probs), 1.0, places=6)
        self.assertAlmostEqual(probs[0], 0.4, places=6)
        self.assertAlmostEqual(probs[1], 0.4, places=6)

    def test_max_pool_prefers_any_evidence(self):
        items = [item("c1", [0.9, 0.05, 0.05]), item("c1", [0.1, 0.1, 0.8])]
        _, probs = ag.pool(items, "max")
        d = dict(zip(ORDER, probs))
        # max lifts insufficient from .05 to .8; after renormalisation supports still leads
        self.assertGreater(d["insufficient"], 0.4)
        self.assertGreater(d["supports"], 0.45)

    def test_noisy_or_monotone(self):
        one = ag.pool([item("c1", [0.5, 0.25, 0.25])], "noisy_or", renormalise=False)
        two = ag.pool([item("c1", [0.5, 0.25, 0.25]), item("c1", [0.5, 0.25, 0.25])], "noisy_or", renormalise=False)
        d1, d2 = dict(zip(ORDER, one[1])), dict(zip(ORDER, two[1]))
        self.assertAlmostEqual(d1["supports"], 0.5, places=6)
        self.assertAlmostEqual(d2["supports"], 0.75, places=6)
        self.assertGreater(d2["supports"], d1["supports"])

    def test_top1_takes_single_most_confident(self):
        items = [item("c1", [0.4, 0.35, 0.25]), item("c1", [0.1, 0.1, 0.8])]
        _, probs = ag.pool(items, "top1")
        self.assertAlmostEqual(probs[2], 0.8, places=6)

    def test_weighted_shifts_to_confident_item(self):
        items = [item("c1", [0.9, 0.05, 0.05]), item("c1", [0.34, 0.33, 0.33])]
        _, probs = ag.pool(items, "weighted")
        self.assertGreater(probs[0], 0.6)

    def test_order_mismatch_raises(self):
        bad = {"id": "y", "label_group": "c1", "order": ("refutes", "supports", "insufficient"), "probs": [0.2, 0.5, 0.3]}
        with self.assertRaises(ValueError):
            ag.pool([item("c1", [0.6, 0.2, 0.2]), bad], "mean")

    def test_aggregate_file_groups_and_keeps_gold(self):
        rows = [item("c1", [0.8, 0.1, 0.1], "supports"), item("c1", [0.2, 0.2, 0.6]),
                item("c2", [0.1, 0.8, 0.1], "refutes")]
        out = ag.aggregate_file(rows, "mean")
        self.assertEqual(len(out), 2)
        c1 = [r for r in out if r["id"] == "c1"][0]
        self.assertEqual(c1["n_items"], 2)
        self.assertEqual(c1["gold"], "supports")

    def test_unknown_strategy_raises(self):
        with self.assertRaises(ValueError):
            ag.pool([item("c1", [0.5, 0.3, 0.2])], "median")

    def test_select_by_insufficient_picks_relevant(self):
        items = [item("c1", [0.1, 0.05, 0.85]),   # irrelevant (high insufficient)
                 item("c1", [0.7, 0.2, 0.1])]     # relevant
        best = ag.select_by(items, ORDER)
        self.assertEqual(best["probs"], [0.7, 0.2, 0.1])
        self.assertIsNone(ag.select_by([], ORDER))


if __name__ == "__main__":
    unittest.main()
