"""Tests for tools/abstain_audit.py.

The point of the tool is to catch one specific lie: "macro-F1 went up" while the model simply started
abstaining. So the tests pin the two views down separately and pin the gate that fires on a two-way drop.
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import abstain_audit as aa  # noqa: E402

L = ["supports", "refutes", "insufficient"]


def row(rid, gold, probs, order=None):
    return {"id": rid, "gold": gold, "order": order or list(L), "probs": probs}


def dump(rows, name="p.jsonl"):
    d = tempfile.mkdtemp()
    path = os.path.join(d, name)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


class TestViews(unittest.TestCase):
    def test_abstention_inflates_macro_f1_but_two_way_reveals_the_loss(self):
        """The real pattern: the base never abstains (insufficient F1 = 0), so merely learning to abstain
        lifts macro-F1; separately the supports/refutes ordering gets worse. Both must show up."""
        base, new = [], []
        for i in range(6):                      # gold supports, all called right
            base.append(row("s%d" % i, "supports", [0.9, 0.05, 0.05]))
            new.append(row("s%d" % i, "supports", [0.9, 0.05, 0.05]))
        for i in range(2):                      # gold supports, ordering flips in the new model
            base.append(row("f%d" % i, "supports", [0.6, 0.3, 0.1]))
            new.append(row("f%d" % i, "supports", [0.2, 0.6, 0.2]))
        for i in range(6):                      # gold insufficient: base calls supports, new abstains
            base.append(row("i%d" % i, "insufficient", [0.8, 0.1, 0.1]))
            new.append(row("i%d" % i, "insufficient", [0.1, 0.1, 0.8]))
        res = aa.audit(new, base)
        self.assertGreater(res["three_class"]["macro_f1"], res["baseline_three_class"]["macro_f1"])
        self.assertLess(res["two_way"]["acc"], res["baseline_two_way"]["acc"])
        self.assertEqual(res["two_way"]["n"], 8)     # only the supports-gold rows
        self.assertEqual(res["paired"]["two_way"]["b_baseline_only"], 2)
        self.assertEqual(res["paired"]["two_way"]["c_new_only"], 0)

    def test_two_way_renormalises_instead_of_trusting_the_raw_argmax(self):
        # raw argmax is insufficient, but among supports/refutes the mass says supports -> two_way must say supports
        rows = [row("1", "supports", [0.45, 0.05, 0.50])]
        self.assertEqual(aa._pred(rows[0]), "insufficient")
        self.assertEqual(aa._pred(rows[0], "binary"), "supports")
        self.assertEqual(aa.two_way(rows)["acc"], 1.0)

    def test_two_way_ignores_gold_insufficient_rows(self):
        rows = [row("1", "insufficient", [0.1, 0.1, 0.8]), row("2", "supports", [0.8, 0.1, 0.1])]
        self.assertEqual(aa.two_way(rows)["n"], 1)

    def test_three_class_reports_per_class_f1(self):
        rows = [row("1", "supports", [0.9, 0.05, 0.05]), row("2", "refutes", [0.9, 0.05, 0.05])]
        pc = aa.three_class(rows)["per_class"]
        self.assertAlmostEqual(pc["supports"]["f1"], 0.6667, places=3)
        self.assertEqual(pc["refutes"]["f1"], 0.0)
        self.assertEqual(pc["insufficient"]["f1"], 0.0)

    def test_empty_inputs_raise(self):
        with self.assertRaises(ValueError):
            aa.audit([])
        with self.assertRaises(ValueError):
            aa.audit([row("1", "supports", [0.9, 0.05, 0.05])], [])

    def test_rows_without_probs_are_skipped_not_counted_wrong(self):
        rows = [row("1", "supports", [0.9, 0.05, 0.05]), {"id": "2", "gold": "refutes"}]
        self.assertEqual(aa.three_class(rows)["n"], 1)


class TestCli(unittest.TestCase):
    def test_gate_fires_on_significant_two_way_drop(self):
        base, new = [], []
        for i in range(20):
            base.append(row(str(i), "supports", [0.7, 0.2, 0.1]))
            base.append(row("r%d" % i, "refutes", [0.2, 0.7, 0.1]))
        for i in range(20):
            if i < 10:   # abstains AND flips the supports/refutes ordering -> genuine two-way loss
                new.append(row(str(i), "supports", [0.2, 0.6, 0.9]))
                new.append(row("r%d" % i, "refutes", [0.6, 0.2, 0.9]))
            else:
                new.append(row(str(i), "supports", [0.7, 0.2, 0.1]))
                new.append(row("r%d" % i, "refutes", [0.2, 0.7, 0.1]))
        b_path, n_path = dump(base, "base.jsonl"), dump(new, "new.jsonl")
        self.assertEqual(aa.main(["--probs", n_path, "--baseline", b_path,
                                  "--fail-on-two-way-drop", "2.0"]), 1)
        self.assertEqual(aa.main(["--probs", n_path, "--baseline", b_path,
                                  "--fail-on-two-way-drop", "80.0"]), 0)
        self.assertEqual(aa.main(["--probs", n_path]), 0)

    def test_gate_does_not_fire_on_insignificant_drop(self):
        base = [row(str(i), "supports", [0.7, 0.2, 0.1]) for i in range(40)]
        new = [row(str(i), "supports", [0.2, 0.6, 0.9] if i == 0 else [0.7, 0.2, 0.1]) for i in range(40)]
        b_path, n_path = dump(base, "base.jsonl"), dump(new, "new.jsonl")
        res = aa.audit(aa.load(n_path), aa.load(b_path))
        self.assertLess(res["two_way"]["delta_vs_baseline"], 0)
        self.assertGreater(res["paired"]["two_way"]["p"], 0.05)
        self.assertEqual(aa.main(["--probs", n_path, "--baseline", b_path,
                                  "--fail-on-two-way-drop", "0.1"]), 0)

    def test_missing_file_returns_2(self):
        self.assertEqual(aa.main(["--probs", os.path.join(tempfile.mkdtemp(), "nope.jsonl")]), 2)

    def test_out_file_is_written(self):
        p = dump([row("1", "supports", [0.9, 0.05, 0.05])])
        out = os.path.join(tempfile.mkdtemp(), "a.json")
        self.assertEqual(aa.main(["--probs", p, "--out", out]), 0)
        with io.open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["three_class"]["n"], 1)


if __name__ == "__main__":
    unittest.main()
