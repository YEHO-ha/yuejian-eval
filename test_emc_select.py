import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import emc_select as es  # noqa: E402


def ev(entail, contradict, neutral, own=False):
    return {"entail": entail, "contradict": contradict, "neutral": neutral, "own": own}


class EmcSelectTest(unittest.TestCase):
    def test_single_support_both_engines(self):
        evs = [ev(0.9, 0.05, 0.05, own=True)]
        self.assertEqual(es.aggregate_max(evs)["label"], "supports")
        m = es.aggregate_emc(evs)
        self.assertEqual(m["label"], "supports")
        self.assertEqual(m["cited"], 0)

    def test_distractor_flips_max_but_not_emc(self):
        # genuine supporting own sentence + unrelated high-neutral distractor
        evs = [ev(0.9, 0.02, 0.05, own=True), ev(0.01, 0.01, 0.99)]
        self.assertEqual(es.aggregate_max(evs)["label"], "insufficient")  # MAX vetoed by distractor neutral
        m = es.aggregate_emc(evs)
        self.assertEqual(m["label"], "supports")                          # EMC robust
        self.assertEqual(m["cited"], 0)

    def test_contradict(self):
        evs = [ev(0.10, 0.80, 0.10, own=True)]
        self.assertEqual(es.aggregate_max(evs)["label"], "refutes")
        self.assertEqual(es.aggregate_emc(evs)["label"], "refutes")

    def test_evidenced_insufficient(self):
        evs = [ev(0.30, 0.30, 0.50)]
        self.assertEqual(es.aggregate_emc(evs)["label"], "insufficient")
        self.assertEqual(es.aggregate_max(evs)["label"], "insufficient")

    def test_abstain_low_confidence(self):
        evs = [ev(0.20, 0.20, 0.20)]
        self.assertEqual(es.aggregate_emc(evs)["label"], "abstain")
        self.assertEqual(es.aggregate_max(evs)["label"], "abstain")

    def test_threshold_effect(self):
        evs = [ev(0.60, 0.10, 0.10)]
        self.assertEqual(es.aggregate_emc(evs, thr=0.5)["label"], "supports")
        self.assertEqual(es.aggregate_emc(evs, thr=0.8)["label"], "abstain")

    def test_probs_vector_input(self):
        evs = [{"probs": [0.9, 0.05, 0.05]}]
        self.assertEqual(es.aggregate_emc(evs)["label"], "supports")

    def test_no_evidence(self):
        r = es.run([{"id": "a", "gold": "supports", "evidences": []}])
        t = r["trace"][0]
        self.assertEqual(t["max"]["label"], "abstain")
        self.assertEqual(t["emc"]["label"], "abstain")

    def test_run_summary_counts(self):
        rows = [
            {"id": "1", "gold": "supports", "evidences": [ev(0.9, 0.02, 0.05, True), ev(0.01, 0.01, 0.99)]},
            {"id": "2", "gold": "refutes", "evidences": [ev(0.1, 0.8, 0.1, True)]},
        ]
        r = es.run(rows, 0.5)
        s = r["summary"]
        self.assertEqual(s["n"], 2)
        self.assertEqual(s["graded"], 2)
        self.assertEqual(s["acc_emc"], 1.0)         # EMC fixes row1, correct row2
        self.assertEqual(s["emc_fixed"], 1)         # row1 wrong under MAX, right under EMC
        self.assertEqual(s["emc_broke"], 0)


if __name__ == "__main__":
    unittest.main()
