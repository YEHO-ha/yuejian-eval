import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def row(i, p, gold):
    return {"id": i, "order": ORDER, "probs": p, "gold": gold}


class BinaryModeTest(unittest.TestCase):
    def test_binarize_renormalises(self):
        r = sp.binarize([row("a", [0.30, 0.10, 0.60], "supports")])[0]
        self.assertEqual(r["order"], ["supports", "refutes"])
        self.assertAlmostEqual(r["probs"][0], 0.75, places=6)
        self.assertAlmostEqual(sum(r["probs"]), 1.0, places=9)

    def test_binarize_leaves_two_class_rows(self):
        r = sp.binarize([{"id": "b", "order": ["supports", "refutes"], "probs": [0.7, 0.3]}])[0]
        self.assertEqual(r["probs"], [0.7, 0.3])

    def test_binary_mode_improves_coverage(self):
        rows = [row("a", [0.45, 0.05, 0.50], "supports"),
                row("b", [0.40, 0.10, 0.50], "supports"),
                row("c", [0.05, 0.45, 0.50], "refutes")]
        a_arg = sp.run(rows)                       # argmax: mostly insufficient -> low conf
        a_bin = sp.run(sp.binarize(rows))          # binary: conf .90/.80/.90
        self.assertGreaterEqual(a_bin["auto"]["auto_n"], a_arg["auto"]["auto_n"])
        self.assertAlmostEqual(a_bin["model_acc"], 1.0, places=6)


if __name__ == "__main__":
    unittest.main()
