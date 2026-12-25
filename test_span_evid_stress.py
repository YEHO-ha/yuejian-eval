"""Tests for tools/span_evid_stress.py (char-localization evidence-count stress, EVIDSTRESS_20261225).

ML-free. What matters:
- char_ap / best_f1 are correct on trivial perfect / empty cases;
- coverage() reflects answer-token overlap;
- the coverage selector picks the correct passage when it covers the answer best;
- mechanism direction: with a high-firing distractor, `all` collapses while `selected` ~ oracle;
- run() produces a K curve; CLI --demo works.
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import span_evid_stress as ses  # noqa: E402


def _span_of(answer, sub):
    a = answer.index(sub)
    return [a, a + len(sub)]


class TestCoreMetrics(unittest.TestCase):
    def test_char_ap_perfect_and_empty(self):
        ans = "the quick brown fox"
        gold = [False] * len(ans)
        gold[4] = gold[5] = True  # "qu"
        perfect = [1.0 if g else 0.0 for g in gold]
        self.assertAlmostEqual(ses.char_ap(perfect, gold), 1.0, places=4)
        self.assertEqual(ses.char_ap([0.0] * len(ans), [False] * len(ans)), 0.0)
        self.assertEqual(ses.char_ap([0.5] * len(ans), [False] * len(ans)), 0.0)

    def test_best_f1_perfect(self):
        ans = "abcdefghij"
        gold = [False] * 10
        gold[2] = gold[3] = True
        probs = [1.0 if g else 0.0 for g in gold]
        self.assertAlmostEqual(ses.best_f1(probs, gold), 1.0, places=4)

    def test_fit_pads_short(self):
        self.assertEqual(len(ses._fit([0.1, 0.2], "abcd")), 4)
        self.assertEqual(ses._fit([0.1, 0.2], "abcd")[3], 0.0)


class TestCoverageAndSelector(unittest.TestCase):
    def test_coverage_extremes(self):
        ans = "alpha beta gamma"
        self.assertAlmostEqual(ses.coverage(ans, "alpha beta gamma delta"), 1.0, places=4)
        self.assertAlmostEqual(ses.coverage(ans, "omega sigma theta"), 0.0, places=4)

    def test_selector_picks_correct_and_selection_beats_all(self):
        ans = "alpha beta gamma delta river"
        gold_span = _span_of(ans, "beta gamma")
        gold = ses._gold_mask(ans, [gold_span])
        cp = [0.02] * len(ans)
        for i in range(gold_span[0], gold_span[1]):
            cp[i] = 0.9
        # distractor fires 0.95 everywhere but does NOT cover the answer
        dp = [0.95] * len(ans)
        row = {"id": "x", "answer": ans, "gold_spans": [gold_span],
               "passages": [
                   {"pid": "c", "text": ans, "correct": True, "char_probs": cp},
                   {"pid": "d", "text": "omega sigma theta kappa token", "correct": False, "char_probs": dp},
               ]}
        arms = ses.row_arms(row, 2)
        o_ap, o_f1, a_ap, a_f1, s_ap, s_f1, hit = arms
        self.assertTrue(hit, "selector should pick the correct passage")
        self.assertAlmostEqual(s_ap, o_ap, places=4)      # selection ~ oracle
        self.assertGreater(s_ap, a_ap)                    # all-evidence collapses under distractor
        self.assertLess(a_ap, o_ap)

    def test_k1_is_oracle_for_used_subset(self):
        # With K=1 only the correct passage is used -> all == oracle, selector hits.
        ans = "alpha beta gamma delta"
        gs = _span_of(ans, "beta")
        cp = [0.02] * len(ans)
        cp[gs[0]:gs[1]] = [0.9]
        row = {"id": "y", "answer": ans, "gold_spans": [gs],
               "passages": [{"pid": "c", "text": ans, "correct": True, "char_probs": cp},
                            {"pid": "d", "text": "zzz zzz", "correct": False, "char_probs": [0.9] * len(ans)}]}
        o_ap, o_f1, a_ap, a_f1, s_ap, s_f1, hit = ses.row_arms(row, 1)
        self.assertTrue(hit)
        self.assertAlmostEqual(a_ap, o_ap, places=4)


class TestRunAndCli(unittest.TestCase):
    def test_run_demo_curve(self):
        rows = ses.synthetic_demo(n=10, seed=7, n_distract=3)
        rep = ses.run(rows, [1, 2, 3])
        self.assertIn("curve", rep)
        c1, c2 = rep["curve"]["1"], rep["curve"]["2"]
        # selector is near-perfect on the synthetic demo
        self.assertGreaterEqual(c2["selector_acc"], 0.99)
        # with >=2 passages (a random distractor), selection beats all-evidence on AP
        self.assertGreaterEqual(c2["sel_AP"], c2["all_AP"])
        self.assertAlmostEqual(c1["sel_AP"], c1["oracle_AP"], places=4)

    def test_cli_demo(self):
        out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "span_evid_stress.py"),
                              "--demo", "--K", "1,2,4"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        rep = json.loads(out.stdout)
        self.assertEqual(len(rep["curve"]), 3)
        self.assertIn("4", rep["curve"])


if __name__ == "__main__":
    unittest.main()
