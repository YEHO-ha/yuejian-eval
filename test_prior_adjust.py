import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import prior_adjust as pa  # noqa: E402

ORDER = ["supports", "refutes", "insufficient"]


class PriorAdjustTest(unittest.TestCase):
    def test_downweight_flips_to_relation(self):
        # original argmax = insufficient; with small prior -> refutes
        probs = [0.2, 0.3, 0.5]
        self.assertEqual(pa.adjust_one(ORDER, probs, 1.0), "insufficient")
        self.assertEqual(pa.adjust_one(ORDER, probs, 0.1), "refutes")

    def test_no_change_when_confident(self):
        probs = [0.9, 0.05, 0.05]
        self.assertEqual(pa.adjust_one(ORDER, probs, 0.1), "supports")

    def test_metrics(self):
        probs_rows = [
            {"id": "a", "order": ORDER, "probs": [0.6, 0.2, 0.2], "gold": "supports"},
            {"id": "b", "order": ORDER, "probs": [0.2, 0.3, 0.5], "gold": "refutes"},
        ]
        preds, gold = pa.run(probs_rows, 0.1)
        self.assertEqual(preds["b"], "refutes")
        m = pa.metrics(preds, gold)
        self.assertEqual(m["accuracy"], 1.0)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "a", "order": ORDER, "probs": [0.2, 0.3, 0.5], "gold": "refutes"}) + "\n")
            out = os.path.join(d, "o.jsonl")
            rc = pa.main(["--probs", p, "--insuff-prior", "0.1", "--out", out])
            self.assertEqual(rc, 0)
            got = json.loads(open(out, encoding="utf-8").readline())
            self.assertEqual(got["pred"], "refutes")

    def test_class_bias_boosts_supports(self):
        # argmax = insufficient (0.4 < 0.5); boosting supports by +1.0 log flips to supports
        probs = [0.4, 0.1, 0.5]
        self.assertEqual(pa.bias_adjust(ORDER, probs, {}), "insufficient")
        self.assertEqual(pa.bias_adjust(ORDER, probs, {"supports": 1.0, "refutes": 0.0, "insufficient": 0.0}), "supports")

    def test_class_bias_zero_is_argmax(self):
        probs = [0.2, 0.3, 0.5]
        self.assertEqual(pa.bias_adjust(ORDER, probs, {"supports": 0.0, "refutes": 0.0, "insufficient": 0.0}), "insufficient")

    def test_cv_bias_runs_and_is_oos_bounded(self):
        # 40 balanced synthetic rows; cv must return metrics over all ids and k chosen biases
        rows = []
        for i in range(40):
            g = ORDER[i % 3]
            # give correct class a slight edge but not always dominant
            probs = [0.4, 0.4, 0.2]
            probs[i % 3] = 0.6
            rows.append({"id": "r%d" % i, "order": ORDER, "probs": probs, "gold": g})
        res, chosen = pa.cv_bias(rows, k=5, seed=7)
        self.assertEqual(res["n"], 40)
        self.assertEqual(len(chosen), 5)
        self.assertTrue(0.0 <= res["accuracy"] <= 1.0)

    def test_class_bias_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "a", "order": ORDER, "probs": [0.4, 0.1, 0.5], "gold": "supports"}) + "\n")
            rc = pa.main(["--probs", p, "--class-bias", "1.0,0,0"])
            self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
