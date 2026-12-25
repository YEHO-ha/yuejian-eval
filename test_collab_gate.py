import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import collab_gate as cg  # noqa: E402

S, R, I = "supports", "refutes", "insufficient"


def probs(s, r, i):
    return [s, r, i]


class CollabGateTest(unittest.TestCase):
    def _run(self, a_rows, b_rows, conf_accept=None):
        pa, ga, oa = self._mk(a_rows)
        pb, _, _ = self._mk(b_rows)
        return cg.run(pa, ga, oa, pb, conf_accept)

    def _mk(self, rows):
        pa, gold, order = {}, {}, []
        for r in rows:
            i = r["id"]
            pa[i] = cg._probs(r)
            gold[i] = r.get("gold")
            order.append(i)
        return pa, gold, order

    def test_agree_auto(self):
        res = self._run(
            [{"id": "a", "gold": S, "probs": probs(0.9, 0.05, 0.05)}],
            [{"id": "a", "scores": probs(0.8, 0.1, 0.1)}])
        t = res["trace"][0]
        self.assertEqual(t["decision"], "auto")
        self.assertEqual(t["label"], S)
        self.assertEqual(t["reason"], "agree")
        self.assertEqual(res["summary"]["auto_cov"], 1.0)

    def test_disagree_handoff(self):
        res = self._run(
            [{"id": "a", "gold": S, "probs": probs(0.9, 0.05, 0.05)}],
            [{"id": "a", "scores": probs(0.1, 0.8, 0.1)}])
        t = res["trace"][0]
        self.assertEqual(t["decision"], "handoff")
        self.assertIsNone(t["label"])
        self.assertEqual(res["summary"]["handoff_rate"], 1.0)

    def test_conf_accept_overrule(self):
        res = self._run(
            [{"id": "a", "gold": S, "probs": probs(0.95, 0.03, 0.02)}],
            [{"id": "a", "scores": probs(0.1, 0.85, 0.05)}],
            conf_accept=0.9)
        t = res["trace"][0]
        self.assertEqual(t["decision"], "auto")
        self.assertEqual(t["label"], S)
        self.assertIn("conf_accept", t["reason"])

    def test_conf_accept_below_thr_still_handoff(self):
        res = self._run(
            [{"id": "a", "gold": S, "probs": probs(0.6, 0.3, 0.1)}],
            [{"id": "a", "scores": probs(0.1, 0.85, 0.05)}],
            conf_accept=0.9)
        self.assertEqual(res["trace"][0]["decision"], "handoff")

    def test_order_mapping(self):
        # order deliberately shuffled -> must map by label name
        row = {"id": "a", "order": [I, S, R], "probs": [0.05, 0.9, 0.05]}
        self.assertEqual(cg._probs(row), [0.9, 0.05, 0.05])

    def test_summary_metrics(self):
        res = self._run(
            [{"id": "1", "gold": S, "probs": probs(0.9, 0.05, 0.05)},
             {"id": "2", "gold": R, "probs": probs(0.8, 0.1, 0.1)},
             {"id": "3", "gold": I, "probs": probs(0.7, 0.2, 0.1)}],
            [{"id": "1", "scores": probs(0.8, 0.1, 0.1)},   # agree, correct
             {"id": "2", "scores": probs(0.8, 0.1, 0.1)},   # agree (both S) -> auto wrong (gold R)
             {"id": "3", "scores": probs(0.1, 0.1, 0.8)}])  # disagree -> handoff
        s = res["summary"]
        self.assertEqual(s["n"], 3)
        self.assertEqual(s["handoff_n"], 1)
        self.assertAlmostEqual(s["auto_cov"], round(2 / 3, 4))
        self.assertAlmostEqual(s["auto_acc"], 0.5)  # 1 of 2 auto correct
        self.assertEqual(s["a_acc"], round(1 / 3, 4))  # A correct only on id1; id2/id3 gold R/I but A=S

    def test_missing_in_b(self):
        res = self._run(
            [{"id": "a", "probs": probs(0.9, 0.05, 0.05)}, {"id": "b", "probs": probs(0.9, 0.05, 0.05)}],
            [{"id": "a", "scores": probs(0.9, 0.05, 0.05)}])
        self.assertEqual(res["summary"]["n"], 1)
        self.assertEqual(res["summary"].get("warn_missing_in_b"), 1)

    def test_duplicate_id_raises(self):
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_cg_dup.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write('{"id":"a","probs":[0.9,0.05,0.05]}\n{"id":"a","probs":[0.9,0.05,0.05]}\n')
        try:
            with self.assertRaises(ValueError):
                cg._load(p)
        finally:
            os.remove(p)

    def test_render_html(self):
        res = self._run(
            [{"id": "a", "gold": S, "probs": probs(0.9, 0.05, 0.05)}],
            [{"id": "a", "scores": probs(0.8, 0.1, 0.1)}])
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_cg.html")
        try:
            cg.render_html(res, p)
            with open(p, encoding="utf-8") as fh:
                html = fh.read()
            self.assertIn("条件协作门控", html)
            self.assertIn("auto_cov", html)
        finally:
            os.remove(p)


if __name__ == "__main__":
    unittest.main()
