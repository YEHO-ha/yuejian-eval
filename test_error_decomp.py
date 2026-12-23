"""error_decomp: error-mass decomposition + fixable ceiling (equal coverage)."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import error_decomp as ed  # noqa: E402


def _row(gold, pred, claim=None, evidence=None):
    r = {"uid": "u", "gold": gold, "pred": pred}
    if claim is not None:
        r["claim"] = claim
    if evidence is not None:
        r["evidence"] = evidence
    return r


class ErrorDecompTest(unittest.TestCase):
    def test_bucket_shares_and_ceiling(self):
        rows = ([_row("refutes", "supports", "A公司2019年成立", "A公司2020年成立")] * 2
                + [_row("supports", "supports", "A公司2019年成立", "A公司2019年成立")] * 8)
        rows = ed.attach(rows)
        res = ed.summarize(rows)
        self.assertEqual(res["n"], 10)
        self.assertEqual(res["total_errors"], 2)
        self.assertAlmostEqual(res["base_acc"], 0.8)
        b = [x for x in res["buckets"] if x["bucket"] == "refutes|high"][0]
        self.assertEqual(b["errors"], 2)
        self.assertAlmostEqual(b["share_of_errors_pct"], 100.0)
        self.assertAlmostEqual(b["oracle_gain_pp"], 20.0)
        self.assertAlmostEqual(res["top_bucket"]["ceiling_acc_if_fixed"], 1.0)

    def test_missing_evidence_goes_unknown(self):
        rows = ed.attach([_row("refutes", "supports")])
        res = ed.summarize(rows)
        self.assertEqual(res["buckets"][0]["bucket"], "refutes|unknown")

    def test_bucket_by_label(self):
        rows = ed.attach([_row("refutes", "supports", "甲", "乙"),
                          _row("supports", "supports", "甲", "甲")])
        res = ed.summarize(rows, bucket_by="label")
        keys = {b["bucket"] for b in res["buckets"]}
        self.assertEqual(keys, {"refutes", "supports"})

    def test_realistic_scenarios(self):
        rows = ed.attach([_row("refutes", "supports", "甲", "乙")] * 2
                         + [_row("supports", "supports", "甲", "甲")] * 8)
        res = ed.summarize(rows, realistic=(0.5,))
        self.assertAlmostEqual(res["realistic"]["fix_all_buckets_50_pct"], 0.9)

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as td:
            dp = os.path.join(td, "p.jsonl")
            with open(dp, "w", encoding="utf-8") as fh:
                for gold, pred in (("refutes", "supports"), ("supports", "supports")):
                    fh.write(json.dumps({"uid": "1", "gold": gold, "pred": pred}, ensure_ascii=False) + "\n")
            outp = os.path.join(td, "d.json")
            rc = ed.main(["--data", dp, "--out", outp])
            self.assertEqual(rc, 0)
            with open(outp, encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertEqual(d["n"], 2)
            self.assertEqual(d["total_errors"], 1)


if __name__ == "__main__":
    unittest.main()
