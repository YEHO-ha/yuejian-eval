import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import native_baseline as nb  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def row(i, p, gold, order=ORDER):
    return {"id": i, "order": list(order), "probs": list(p), "gold": gold}


class CanonicalizeTest(unittest.TestCase):
    def test_map_native_labels_and_aggregate(self):
        # native order with NLI names; ENTAILMENT->supports etc.
        r = {"id": "a", "order": ["CONTRADICTION", "NEUTRAL", "ENTAILMENT"], "probs": [0.2, 0.3, 0.5], "gold": "supports"}
        cmap = nb.parse_map("CONTRADICTION:refutes,NEUTRAL:insufficient,ENTAILMENT:supports")
        o, p = nb.canonicalize(r, cmap)
        self.assertEqual(o, ["supports", "refutes", "insufficient"])
        self.assertEqual(dict(zip(o, p)), {"supports": 0.5, "refutes": 0.2, "insufficient": 0.3})

    def test_identity_when_canonical(self):
        o, p = nb.canonicalize(row("a", [0.5, 0.2, 0.3], "supports"), {})
        self.assertEqual(dict(zip(o, p)), {"supports": 0.5, "refutes": 0.2, "insufficient": 0.3})

    def test_bad_label_raises(self):
        r = {"id": "a", "order": ["foo"], "probs": [1.0], "gold": "supports"}
        with self.assertRaises(ValueError):
            nb.canonicalize(r, {})


class ScoreTest(unittest.TestCase):
    def test_acc_and_macro(self):
        pairs = [
            (list(ORDER), [0.8, 0.1, 0.1], "supports"),
            (list(ORDER), [0.1, 0.8, 0.1], "refutes"),
            (list(ORDER), [0.1, 0.1, 0.8], "insufficient"),
        ]
        s = nb.score(pairs)
        self.assertAlmostEqual(s["acc"], 1.0, places=6)
        self.assertAlmostEqual(s["macroF1"], 1.0, places=6)

    def test_partial(self):
        pairs = [
            (list(ORDER), [0.8, 0.1, 0.1], "supports"),   # ok
            (list(ORDER), [0.7, 0.2, 0.1], "refutes"),    # wrong
        ]
        s = nb.score(pairs)
        self.assertAlmostEqual(s["acc"], 0.5, places=6)


class CompareTest(unittest.TestCase):
    def test_gap_and_mcnemar_counts(self):
        # native wrong on a,b ; trained right on a,b ; both right on c ; trained wrong on d, native right on d
        native = [
            row("a", [0.3, 0.45, 0.25], "supports"),   # native wrong (refutes wins)
            row("b", [0.4, 0.35, 0.25], "refutes"),    # native wrong
            row("c", [0.9, 0.05, 0.05], "supports"),   # both right
            row("d", [0.9, 0.05, 0.05], "supports"),   # native right
        ]
        trained = [
            row("a", [0.9, 0.05, 0.05], "supports"),   # trained right
            row("b", [0.05, 0.9, 0.05], "refutes"),    # trained right
            row("c", [0.9, 0.05, 0.05], "supports"),   # both right
            row("d", [0.05, 0.05, 0.9], "supports"),   # trained wrong
        ]
        res = nb.compare(native, trained)
        self.assertEqual(res["n"], 4)
        self.assertEqual(res["mcnemar"]["native_wrong_trained_right"], 2)
        self.assertEqual(res["mcnemar"]["native_right_trained_wrong"], 1)
        self.assertAlmostEqual(res["native"]["acc"], 0.5, places=6)
        self.assertAlmostEqual(res["trained"]["acc"], 0.75, places=6)
        self.assertAlmostEqual(res["delta"]["acc_pp"], 25.0, places=4)

    def test_gold_mismatch_raises(self):
        native = [row("a", [0.9, 0.05, 0.05], "supports")]
        trained = [row("a", [0.9, 0.05, 0.05], "refutes")]
        with self.assertRaises(ValueError):
            nb.compare(native, trained)


class McNemarTest(unittest.TestCase):
    def test_no_discordant_is_one(self):
        self.assertEqual(nb.mcnemar_exact(0, 0), 1.0)

    def test_symmetric(self):
        self.assertAlmostEqual(nb.mcnemar_exact(10, 2), nb.mcnemar_exact(2, 10), places=12)

    def test_lopsided_is_significant(self):
        self.assertLess(nb.mcnemar_exact(40, 5), 0.05)

    def test_balanced_not_significant(self):
        self.assertGreater(nb.mcnemar_exact(20, 20), 0.9)


if __name__ == "__main__":
    unittest.main()
