"""Local relation backend tests (no torch needed; logits stubbed). Run: python -m unittest test_local_backend."""
import os
import tempfile
import unittest

import yuejian_eval as y
from local_backend import relation_from_logits, softmax, LocalRelationAdapter


class StubAdapter(LocalRelationAdapter):
    def __init__(self, logits):
        super().__init__("unused-model-dir")
        self._logits = list(logits)

    def _infer_logits(self, sample):
        return list(self._logits)


class LocalBackendTests(unittest.TestCase):
    def test_relation_positional(self):
        self.assertEqual(relation_from_logits([0.9, 0.1, 0.0]), "supports")
        self.assertEqual(relation_from_logits([0.0, 0.9, 0.1]), "refutes")
        self.assertEqual(relation_from_logits([0.0, 0.1, 0.9]), "insufficient")
        self.assertEqual(relation_from_logits([0, 0, 1], ("a", "b", "c")), "c")
        with self.assertRaises(ValueError):
            relation_from_logits([0, 1])

    def test_softmax_sums_to_one(self):
        self.assertAlmostEqual(sum(softmax([1, 2, 3])), 1.0)

    def test_predict_relation_only(self):
        out = StubAdapter([0, 2, 0]).predict({"question": "q", "answer": "a", "evidence": [], "lang": "zh"})
        self.assertEqual(out["status"], "completed")
        self.assertEqual(out["relation"], "refutes")
        self.assertEqual(out["evidence_ids"], [])
        self.assertEqual(len(out["scores"]), 3)

    def test_validate_output_capability(self):
        sample = {"answer": "答案", "evidence": [{"id": "E1", "text": "x"}]}
        good = {"relation": "supports", "evidence_ids": [], "spans": []}
        y.validate_output(good, sample, require_citation=False)  # legal for relation-only model
        with self.assertRaises(ValueError):
            y.validate_output(good, sample, require_citation=True)

    def test_infer_relation_only_backend(self):
        samples = {"s1": {"id": "s1", "question": "q", "answer": "a", "group_id": "g", "lang": "zh",
                          "evidence": [], "reference": {"relation": "refutes", "evidence_ids": [], "spans": []}}}
        outs = list(y.infer(samples, StubAdapter([0, 5, 0])))
        self.assertEqual(outs[0]["status"], "completed")
        self.assertEqual(outs[0]["relation"], "refutes")

    def test_runner_relation_only(self):
        from runner import Runner
        samples = {"s%d" % i: {"id": "s%d" % i, "question": "q", "answer": "a", "group_id": "g",
                               "lang": "zh", "evidence": [],
                               "reference": {"relation": "insufficient", "evidence_ids": [], "spans": []}}
                   for i in range(3)}
        cp = os.path.join(tempfile.mkdtemp(), "cp.json")
        summary = Runner(StubAdapter([0, 0, 5]), cp, {"v": 1}).run(samples)
        self.assertEqual(summary["status"], {"completed": 3})


if __name__ == "__main__":
    unittest.main()
