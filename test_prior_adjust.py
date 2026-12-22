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


if __name__ == "__main__":
    unittest.main()
