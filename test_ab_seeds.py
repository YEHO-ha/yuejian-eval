"""Unit tests for tools/ab_seeds.py (arm x seed A/B comparison)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import ab_seeds  # noqa: E402


def _write(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


class TestSummarize(unittest.TestCase):
    def test_mean_sd_and_mde(self):
        d = {i: ("a", "a") for i in range(10)}
        runs = [d, d, d]
        s = ab_seeds.summarize_arm(runs)
        self.assertEqual(s["runs"], 3)
        self.assertEqual(s["mean"], 1.0)
        self.assertEqual(s["sd"], 0.0)
        self.assertEqual(s["mde_pp"], 0.0)

    def test_mde_scales_with_sd(self):
        full = {i: ("a", "a") for i in range(100)}
        half = {i: ("a", "a" if i < 50 else "b") for i in range(100)}
        s = ab_seeds.summarize_arm([full, half, half])
        self.assertAlmostEqual(s["mean"], 0.6667, places=3)
        self.assertGreater(s["sd"], 0.2)
        self.assertGreater(s["mde_pp"], 0)


class TestCompare(unittest.TestCase):
    def _mk(self, n, wrong_ids):
        return {i: ("a", "b" if i in wrong_ids else "a") for i in range(n)}

    def test_per_run_mcnemar_counts(self):
        a = self._mk(100, set())
        b = self._mk(100, set(range(40)))       # A right, B wrong on 40 -> b=40, c=0
        c = ab_seeds.compare([a], [b], sorted(a), sorted(b))
        self.assertEqual(c["n"], 100)
        self.assertEqual(c["per_run"][0]["b"], 40)
        self.assertEqual(c["per_run"][0]["c"], 0)
        self.assertLess(c["per_run"][0]["p"], 0.05)
        self.assertEqual(c["mean_delta_pp"], -40.0)
        self.assertEqual(c["verdict"], "significant")

    def test_inconclusive_when_below_mde(self):
        a1 = self._mk(100, set())
        a2 = self._mk(100, set(range(3)))
        a3 = self._mk(100, set(range(6)))
        b1 = self._mk(100, set(range(2)))
        b2 = self._mk(100, set(range(5)))
        b3 = self._mk(100, set(range(4)))
        c = ab_seeds.compare([a1, a2, a3], [b1, b2, b3], sorted(a1), sorted(a1))
        self.assertIn(c["verdict"], ("inconclusive", "inconsistent"))

    def test_alignment_keeps_common_ids_only(self):
        a = {str(i): ("a", "a") for i in range(10)}
        b = {str(i): ("a", "a") for i in range(5, 15)}
        ids = ab_seeds.align_runs([a], [b])
        self.assertEqual(ids, [str(i) for i in range(5, 10)])
        c = ab_seeds.compare([a], [b], ids, ids)
        self.assertEqual(c["n"], 5)


class TestCLI(unittest.TestCase):
    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            def dump(name, wrong):
                p = os.path.join(tmp, name)
                _write(p, [{"uid": str(i), "gold": "supports",
                            "pred": "refutes" if i in wrong else "supports"} for i in range(20)])
                return p
            a = [dump("a%d.jsonl" % k, set()) for k in range(3)]
            b = [dump("b%d.jsonl" % k, set(range(6))) for k in range(3)]
            js = os.path.join(tmp, "out.json")
            md = os.path.join(tmp, "out.md")
            rc = ab_seeds.main(["--arm", "A=" + ",".join(a), "--arm", "B=" + ",".join(b),
                                "--json-out", js, "--md-out", md])
            self.assertEqual(rc, 0)
            rep = json.load(open(js, encoding="utf-8"))
            self.assertEqual(rep["n"], 20)
            self.assertEqual(rep["arms"]["A"]["mean"], 1.0)
            self.assertEqual(rep["arms"]["B"]["mean"], 0.7)
            pair = rep["pairs"]["A vs B"]
            self.assertEqual(pair["mean_delta_pp"], -30.0)
            self.assertEqual(pair["verdict"], "significant")
            text = open(md, encoding="utf-8").read()
            self.assertIn("Arm x seed", text)
            self.assertIn("significant", text)


if __name__ == "__main__":
    unittest.main()
