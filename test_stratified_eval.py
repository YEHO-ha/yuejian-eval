import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import stratified_eval as se  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def prow(i, probs, gold):
    return {"id": i, "order": ORDER, "probs": probs, "gold": gold}


class StratifiedTest(unittest.TestCase):
    def test_len_buckets_and_accuracy(self):
        data = [{"id": "a", "evidence": "短" * 10}, {"id": "b", "evidence": "长" * 300}]
        probs = [prow("a", [0.8, 0.1, 0.1], "supports"), prow("b", [0.1, 0.1, 0.8], "supports")]
        rep = se.evaluate(probs, data, by="len", bins=[0, 100, 1000])
        self.assertEqual(rep["strata"]["0-100"]["n"], 1)
        self.assertEqual(rep["strata"]["0-100"]["accuracy"], 1.0)
        self.assertEqual(rep["strata"]["100-1000"]["accuracy"], 0.0)

    def test_auto_archive_per_stratum(self):
        data = [{"id": "a", "evidence": "x" * 10}, {"id": "b", "evidence": "y" * 10}]
        probs = [prow("a", [0.95, 0.03, 0.02], "supports"), prow("b", [0.5, 0.3, 0.2], "refutes")]
        rep = se.evaluate(probs, data, by="len", bins=[0, 100, 1000], conf=0.9, margin=0.5)
        b = rep["strata"]["0-100"]
        self.assertEqual(b["auto_n"], 1)
        self.assertEqual(b["auto_accuracy"], 1.0)
        self.assertEqual(b["auto_coverage"], 0.5)

    def test_count_strata_and_list_evidence(self):
        data = [{"id": "a", "evidence": [{"text": "e1"}]},
                {"id": "b", "evidence": [{"text": "e1"}, {"text": "e2"}, {"text": "e3"}]}]
        probs = [prow("a", [0.9, 0.05, 0.05], "supports"), prow("b", [0.2, 0.7, 0.1], "refutes")]
        rep = se.evaluate(probs, data, by="count")
        self.assertEqual(rep["strata"]["1-2"]["n"], 1)
        self.assertEqual(rep["strata"]["3-4"]["accuracy"], 1.0)

    def test_binary_mode_uses_sup_ref_only(self):
        data = [{"id": "a", "evidence": "x" * 10}]
        probs = [prow("a", [0.4, 0.35, 0.25], "supports")]
        rep = se.evaluate(probs, data, by="len", bins=[0, 100, 1000], mode="binary", conf=0.4, margin=0.0)
        st = rep["strata"]["0-100"]
        # binary renormalises sup/ref: .4/(.75)=.533 >= .35/.75 -> supports, conf .533
        self.assertEqual(st["auto_n"], 1)

    def test_sentence_count_strata(self):
        data = [{"id": "a", "evidence": "一句话。"},
                {"id": "b", "evidence": "第一句。第二句。第三句！"}]
        probs = [prow("a", [0.9, 0.05, 0.05], "supports"), prow("b", [0.2, 0.7, 0.1], "refutes")]
        rep = se.evaluate(probs, data, by="sent")
        self.assertEqual(rep["strata"]["1-2"]["n"], 1)
        self.assertEqual(rep["strata"]["3-5"]["accuracy"], 1.0)

    def test_missing_data_row_skipped(self):
        rep = se.evaluate([prow("zzz", [0.9, 0.05, 0.05], "supports")], [], by="len")
        self.assertEqual(rep["strata"], {})


if __name__ == "__main__":
    unittest.main()
