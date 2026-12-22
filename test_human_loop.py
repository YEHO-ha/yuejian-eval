import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import human_loop as hl  # noqa: E402

LAB = ["supports", "refutes", "insufficient"]


def row(i, probs, gold):
    return {"id": i, "order": LAB, "probs": probs, "gold": gold}


class HumanLoopTest(unittest.TestCase):
    def test_model_acc_and_curve(self):
        rows = [
            row("a", [0.9, 0.05, 0.05], "supports"),   # confident correct
            row("b", [0.34, 0.33, 0.33], "refutes"),    # uncertain, wrong
        ]
        rep = hl.curve(rows, steps=[0.0, 1.0])
        self.assertEqual(rep["n"], 2)
        self.assertEqual(rep["model_acc"], 0.5)
        self.assertEqual(rep["curve"][0]["hybrid_acc"], 0.5)   # 0% human
        self.assertEqual(rep["curve"][1]["hybrid_acc"], 1.0)   # 100% human fixes b

    def test_auto_archive_gate(self):
        rows = [row("a", [0.95, 0.03, 0.02], "supports"),
                row("b", [0.4, 0.35, 0.25], "refutes")]
        rep = hl.curve(rows)
        self.assertEqual(rep["auto_archive"]["n"], 1)
        self.assertEqual(rep["auto_archive"]["acc"], 1.0)

    def test_uncertain_first(self):
        rows = [row("easy", [0.99, 0.005, 0.005], "supports"),
                row("hard", [0.5, 0.45, 0.05], "refutes")]
        rep = hl.curve(rows, steps=[0.5])
        # one human review should be spent on the uncertain item -> everything correct
        self.assertEqual(rep["curve"][0]["hybrid_acc"], 1.0)


if __name__ == "__main__":
    unittest.main()
