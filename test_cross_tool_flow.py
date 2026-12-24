"""Cross-tool end-to-end smoke: three workbench tools interoperate on ONE shared dataset/format.

Chains (all ML-free, stdlib):
  evidence_stress.run(...)        -> evidence-count degradation curve
  branch_align.align(gold, {A,B}) -> same-denominator accuracy + paired net verdict
  version_regression.compare(...) -> kept/fixed/regressed transitions
on the SAME ids/gold, proving they consume a common {id,...} / relation schema end to end.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import evidence_stress as es      # noqa: E402
import branch_align as ba         # noqa: E402
import version_regression as vr   # noqa: E402


GOLD = {"a": "supports", "b": "refutes", "c": "supports", "d": "insufficient"}
SAMPLES = [
    {"id": "a", "answer": "永康街是台北美食街", "evidence": [{"id": "e0", "text": "永康街是台北美食街"}], "reference": {"relation": "supports"}},
    {"id": "b", "answer": "他1819年出生", "evidence": [{"id": "e0", "text": "他1817年出生"}], "reference": {"relation": "refutes"}},
    {"id": "c", "answer": "晴報2011年創刊", "evidence": [{"id": "e0", "text": "晴報2011年創刊"}], "reference": {"relation": "supports"}},
    {"id": "d", "answer": "某說法", "evidence": [{"id": "e0", "text": "某證據"}], "reference": {"relation": "insufficient"}},
]


def preds(mapping):
    return {k: {"id": k, "predicted": v, "gold": GOLD[k]} for k, v in mapping.items()}


class TestCrossToolFlow(unittest.TestCase):
    def test_three_tools_share_schema(self):
        # 1) evidence_stress: multi-evidence curve on the shared samples
        curve = es.run(SAMPLES, es.stub_scorer(), [1, 2], use_select=False, seed=17)
        self.assertEqual(set(curve), {1, 2})
        self.assertTrue(all(0.0 <= v <= 1.0 for v in curve.values()))

        # 2) branch_align: same gold/denominator over two prediction branches (dicts of id->row)
        pA = preds({"a": "supports", "b": "supports", "c": "supports", "d": "insufficient"})
        pB = preds({"a": "supports", "b": "refutes", "c": "supports", "d": "insufficient"})
        rep = ba.align(GOLD, {"A": {k: v["predicted"] for k, v in pA.items()},
                              "B": {k: v["predicted"] for k, v in pB.items()}})
        self.assertEqual(rep["n"], 4)
        self.assertEqual(rep["pairs"][0]["onlyB_correct"], 1)  # b fixed

        # 3) version_regression: kept/fixed/regressed on the same rows
        cmp_ = vr.compare(pA, pB)
        self.assertEqual(cmp_["transitions"]["fixed"], 1)
        self.assertEqual(cmp_["coverage"]["ids_identical"], True)


if __name__ == "__main__":
    unittest.main()
