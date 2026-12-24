"""Tests for tools/gate_fit.py - the per-artifact auto-archive gate.

The behaviour worth locking is the L47 lesson itself: a better artifact under an old gate can archive more
rows while being *less* accurate inside the archive, and `compare` must flag that instead of reporting a
gain. Everything is synthetic, so these tests do not need torch or the research data.
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import gate_fit  # noqa: E402


def row(i, gold, conf, pred=None):
    """One probs row: the predicted label carries `conf`, the rest share the remainder."""
    labels = ["supports", "refutes", "insufficient"]
    pred = pred or gold
    others = [l for l in labels if l != pred]
    p = [0.0, 0.0, 0.0]
    p[labels.index(pred)] = conf
    for l in others:
        p[labels.index(l)] = (1.0 - conf) / 2.0
    return {"id": "r%d" % i, "gold": gold, "order": labels, "probs": p}


def write(rows, d, name="probs.jsonl"):
    path = os.path.join(d, name)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


class TestScore(unittest.TestCase):
    def test_all_correct_high_conf_is_fully_archived(self):
        rows = [row(i, "supports", 0.99) for i in range(10)]
        s = gate_fit.score(rows, 0.95, 0.0)
        self.assertEqual(s["n"], 10)
        self.assertEqual(s["auto_n"], 10)
        self.assertAlmostEqual(s["coverage"], 1.0)
        self.assertAlmostEqual(s["auto_acc"], 1.0)

    def test_confidence_gate_excludes_low_conf_rows(self):
        rows = [row(i, "supports", 0.99) for i in range(4)] + [row(i + 10, "supports", 0.70) for i in range(6)]
        s = gate_fit.score(rows, 0.95, 0.0)
        self.assertEqual(s["auto_n"], 4)
        self.assertAlmostEqual(s["coverage"], 0.4)

    def test_unlabeled_rows_are_skipped_not_scored_as_wrong(self):
        rows = [row(1, "supports", 0.99), {"id": "u1", "order": ["supports", "refutes", "insufficient"],
                                           "probs": [0.9, 0.05, 0.05]},
                {"id": "u2", "gold": "unknown", "order": ["supports"], "probs": [0.9]}]
        s = gate_fit.score(rows, 0.9, 0.0)
        self.assertEqual(s["n"], 1)
        self.assertAlmostEqual(s["auto_acc"], 1.0)

    def test_no_labeled_rows_raises(self):
        with self.assertRaises(ValueError):
            gate_fit.score([{"id": "u", "probs": [0.5, 0.3, 0.2]}], 0.9, 0.0)

    def test_margin_gate_rejects_close_calls(self):
        # argmax right but runner-up is almost as high -> margin ~0 -> excluded by margin>=0.5
        r = {"id": "m", "gold": "supports", "order": ["supports", "refutes", "insufficient"],
             "probs": [0.51, 0.49, 0.0]}
        self.assertEqual(gate_fit.score([r], 0.0, 0.5)["auto_n"], 0)
        self.assertEqual(gate_fit.score([r], 0.0, 0.0)["auto_n"], 1)


class TestFit(unittest.TestCase):
    def test_fit_takes_highest_coverage_gate_that_meets_the_target(self):
        # 50 correct @.96 (safe), 50 wrong @.80 -> only the .95+ region may be archived
        rows = [row(i, "supports", 0.96) for i in range(50)] + [row(i + 100, "supports", 0.80, pred="refutes")
                                                               for i in range(50)]
        f = gate_fit.fit(rows, target_acc=0.95, min_coverage=0.2)
        self.assertTrue(f["ok"])
        self.assertGreaterEqual(f["gate"]["conf"], 0.95)
        self.assertAlmostEqual(f["coverage"], 0.5)
        self.assertAlmostEqual(f["auto_acc"], 1.0)

    def test_infeasible_target_is_reported_not_guessed(self):
        rows = [row(i, "supports", 0.99, pred="refutes") for i in range(20)]  # 100% wrong, all confident
        f = gate_fit.fit(rows, target_acc=0.95, min_coverage=0.2)
        self.assertFalse(f["ok"])
        self.assertIn("no gate reaches", f["reason"])

    def test_min_coverage_is_respected(self):
        rows = [row(i, "supports", 0.99) for i in range(10)] \
            + [row(i + 100, "supports", 0.60, pred="refutes") for i in range(90)]
        f = gate_fit.fit(rows, target_acc=0.95, min_coverage=0.5)
        self.assertFalse(f["ok"])  # only 10% is trustworthy, so the 50% coverage floor cannot be met
        self.assertIn("coverage", f["reason"])


class TestCompare(unittest.TestCase):
    def test_drop_in_transfer_is_flagged(self):
        # A: archives half, perfectly. B: more confident overall, but has confident errors,
        # so under A's gate it archives everything at 80% accuracy.
        a = [row(i, "supports", 0.96) for i in range(50)] \
            + [row(i + 100, "supports", 0.80, pred="refutes") for i in range(25)] \
            + [row(i + 200, "supports", 0.80) for i in range(25)]
        b = [row(i, "supports", 0.99) for i in range(60)] \
            + [row(i + 100, "supports", 0.96) for i in range(20)] \
            + [row(i + 200, "supports", 0.97, pred="refutes") for i in range(20)]  # wrong, and high confidence
        res = gate_fit.compare(a, b, target_acc=0.95, min_coverage=0.2, names=("old", "new"))
        self.assertEqual(res["verdict"], "refit required")
        self.assertTrue(res["warnings"])
        self.assertGreater(res["drop_in"]["new"]["coverage"], res["own_gate"]["old"]["coverage"])
        self.assertAlmostEqual(res["own_gate"]["new"]["auto_acc"], 1.0)
        self.assertGreaterEqual(res["fit"]["new"]["gate"]["conf"], 0.99)

    def test_clean_transfer_is_not_flagged(self):
        a = [row(i, "supports", 0.99) for i in range(30)]
        b = [row(i, "supports", 0.99) for i in range(30)]
        res = gate_fit.compare(a, b, target_acc=0.95, min_coverage=0.2, names=("old", "new"))
        self.assertEqual(res["verdict"], "gate transfers cleanly")
        self.assertEqual(res["warnings"], [])


class TestCli(unittest.TestCase):
    def test_fit_and_check_exit_codes(self):
        d = tempfile.mkdtemp()
        good = write([row(i, "supports", 0.99) for i in range(20)], d, "good.jsonl")
        bad = write([row(i, "supports", 0.99, pred="refutes") for i in range(20)], d, "bad.jsonl")
        self.assertEqual(gate_fit.main(["fit", good]), 0)
        self.assertEqual(gate_fit.main(["fit", bad]), 2)
        self.assertEqual(gate_fit.main(["check", good, "--conf", "0.95"]), 0)
        self.assertEqual(gate_fit.main(["check", bad, "--conf", "0.95"]), 1)

    def test_out_file_is_written(self):
        d = tempfile.mkdtemp()
        good = write([row(i, "supports", 0.99) for i in range(10)], d)
        out = os.path.join(d, "gate.json")
        gate_fit.main(["fit", good, "--out", out])
        with io.open(out, encoding="utf-8") as fh:
            res = json.load(fh)
        self.assertTrue(list(res.values())[0]["ok"])


if __name__ == "__main__":
    unittest.main()
