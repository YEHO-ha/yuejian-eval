import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402

LAB = ["supports", "refutes", "insufficient"]


def row(i, probs, gold=None):
    r = {"id": i, "order": LAB, "probs": probs}
    if gold:
        r["gold"] = gold
    return r


class ServicePipelineTest(unittest.TestCase):
    def test_split_without_gold(self):
        rows = [row("a", [0.95, 0.03, 0.02]), row("b", [0.4, 0.35, 0.25])]
        rep = sp.run(rows)
        self.assertEqual(rep["auto"]["auto_n"], 1)
        self.assertEqual(rep["human_n"], 1)
        self.assertIn("audit", rep)
        self.assertNotIn("strategies", rep)

    def test_with_gold_strategies(self):
        rows = [
            row("a", [0.95, 0.03, 0.02], "supports"),   # auto, correct
            row("b", [0.93, 0.04, 0.03], "refutes"),    # auto, WRONG
            row("c", [0.25, 0.50, 0.25], "refutes"),    # human, correct
        ]
        rep = sp.run(rows)
        self.assertEqual(rep["auto"]["auto_n"], 2)
        self.assertEqual(rep["auto"]["err_rate"], 0.5)
        s = rep["strategies"]
        self.assertAlmostEqual(s["accept_as_is"], 2 / 3, places=4)   # a,c correct
        self.assertAlmostEqual(s["full_rework"], 1.0, places=4)      # rework fixes b

    def test_detect_then_rework_between(self):
        rows = [row("a", [0.95, 0.03, 0.02], "supports"),
                row("b", [0.93, 0.04, 0.03], "refutes")]
        rep = sp.run(rows)
        s = rep["strategies"]
        self.assertGreaterEqual(s["detect_then_rework"], s["accept_as_is"])
        self.assertGreater(s["p_detect"], 0.5)


    def test_to_spec_blocks(self):
        rows = [row("a", [0.95, 0.03, 0.02], "supports"),
                row("b", [0.93, 0.04, 0.03], "refutes")]
        spec = sp.to_spec(sp.run(rows))
        self.assertEqual(spec["title"], "服务流水线报告")
        types = [b["type"] for b in spec["blocks"]]
        self.assertIn("table", types)
        self.assertIn("bars", types)
        bars = [b for b in spec["blocks"] if b["type"] == "bars"][0]["data"]
        self.assertIn("抽检→整批重审", bars)


    def test_pick_plan_respects_budget(self):
        rows = [row("a", [0.95, 0.03, 0.02], "supports"),
                row("b", [0.93, 0.04, 0.03], "refutes"),
                row("c", [0.25, 0.50, 0.25], "refutes")]
        rep = sp.run(rows)
        best = sp.pick_plan(rep, 0.99, budget=1.0, rows=rows)
        self.assertIsNotNone(best)
        self.assertGreaterEqual(best["acc"], 0.99)
        self.assertLessEqual(best["work_frac"], 1.0)
        self.assertIsNone(sp.pick_plan(rep, 1.01, rows=rows))  # impossible target


if __name__ == "__main__":
    unittest.main()
