import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402
import archive_sweep as asw  # noqa: E402


def rows():
    out = []
    for i, (p, g) in enumerate([([0.95, 0.03, 0.02], "supports"), ([0.5, 0.3, 0.2], "refutes"),
                                ([0.2, 0.75, 0.05], "refutes")]):
        out.append({"id": str(i), "order": ["supports", "refutes", "insufficient"], "probs": p, "gold": g})
    return out


class UnifyFrontierTest(unittest.TestCase):
    def test_table_matches_archive_sweep(self):
        r = rows()
        f = sp.frontier(r, mode="argmax")
        t = asw.sweep(r, "argmax")["table"]
        self.assertEqual(f["table"], t)

    def test_binary_mode_table(self):
        r = rows()
        f = sp.frontier(r, mode="binary")
        t = asw.sweep(r, "binary")["table"]
        self.assertEqual(f["table"], t)
        self.assertTrue(all(x["conf"] for x in f["table"]))

    def test_targets_still_present(self):
        f = sp.frontier(rows(), targets=(0.5,))
        self.assertIn("0.5", f["targets"])
        self.assertGreaterEqual(f["targets"]["0.5"]["acc"], 0.5)


if __name__ == "__main__":
    unittest.main()
