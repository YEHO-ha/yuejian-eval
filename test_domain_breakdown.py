# -*- coding: utf-8 -*-
"""Tests for tools/domain_breakdown.py (per-domain accuracy + Wilson CI + optional cross-split stability)."""
import io
import json
import os
import tempfile
import unittest

import tools.domain_breakdown as dmb


def _write_jsonl(rows):
    fd, p = tempfile.mkstemp(suffix=".jsonl"); os.close(fd)
    with io.open(p, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return p


ORDER = ["supports", "refutes", "insufficient"]


def row(i, gold, ps, prf, pin=0.0):
    return {"id": "r%d" % i, "gold": gold, "order": ORDER, "probs": [ps, prf, pin]}


class TestDomainBreakdown(unittest.TestCase):
    def test_binary_per_domain_and_overall(self):
        rows = [
            row(1, "supports", 0.8, 0.1, 0.1),   # correct
            row(2, "refutes", 0.2, 0.7, 0.1),    # correct
            row(3, "supports", 0.3, 0.6, 0.1),   # wrong (predicts refutes)
        ]
        pmap = {"r1": "A", "r2": "A", "r3": "B"}
        pp = _write_jsonl(rows); mp = _write_jsonl([{"id": k, "domain": v} for k, v in pmap.items()])
        res = dmb.build(pp, mp, mode="binary")
        self.assertEqual(res["n"], 3)
        self.assertAlmostEqual(res["overall_acc"], round(2 / 3, 4), places=4)
        da = {x["domain"]: x for x in res["per_domain"]}
        self.assertEqual(da["A"]["n"], 2); self.assertEqual(da["A"]["acc"], 1.0)
        self.assertEqual(da["B"]["n"], 1); self.assertEqual(da["B"]["acc"], 0.0)
        os.remove(pp); os.remove(mp)

    def test_binary_projection_ignores_insufficient_high(self):
        # insufficient is the argmax but gold binary -> binary prediction still sup/ref
        rows = [row(1, "supports", 0.30, 0.10, 0.60)]
        pp = _write_jsonl(rows); mp = _write_jsonl([{"id": "r1", "domain": "A"}])
        res = dmb.build(pp, mp, mode="binary")
        self.assertEqual(res["per_domain"][0]["acc"], 1.0)          # projected -> supports
        self.assertAlmostEqual(res["per_domain"][0]["insuff_argmax_rate"], 1.0, places=4)
        os.remove(pp); os.remove(mp)

    def test_argmax_mode_counts_insufficient(self):
        rows = [{"id": "r1", "gold": "supports", "order": ORDER, "probs": [0.2, 0.2, 0.6]}]
        pp = _write_jsonl(rows); mp = _write_jsonl([{"id": "r1", "domain": "A"}])
        res = dmb.build(pp, mp, mode="argmax")
        self.assertEqual(res["mode"], "argmax")
        self.assertEqual(res["per_domain"][0]["acc"], 0.0)                    # argmax = insufficient, gold supports
        self.assertAlmostEqual(res["per_domain"][0]["insuff_argmax_rate"], 1.0, places=4)
        os.remove(pp); os.remove(mp)

    def test_wilson_ci_in_range_and_narrows(self):
        lo1, hi1 = dmb._wilson(5, 10)
        lo2, hi2 = dmb._wilson(500, 1000)
        self.assertTrue(0.0 <= lo1 <= hi1 <= 1.0)
        self.assertLess(hi2 - lo2, hi1 - lo1)  # larger n -> narrower
        self.assertIsNone(dmb._wilson(0, 0)[0])

    def test_load_map_json_dict_and_jsonl(self):
        fd, p = tempfile.mkstemp(suffix=".json"); os.close(fd)
        with io.open(p, "w", encoding="utf-8") as f:
            json.dump({"x": "D1", "y": "D2"}, f)
        self.assertEqual(dmb._load_map(p), {"x": "D1", "y": "D2"})
        os.remove(p)
        j = _write_jsonl([{"uid": "u1", "domain": "Z"}])
        self.assertEqual(dmb._load_map(j), {"u1": "Z"})
        os.remove(j)

    def test_stability_spearman_and_lowest(self):
        # same domain map; A: P high / Q low ; B: P low / Q high  -> perfect rank inversion (rho = -1)
        good = lambda i: row(i, "supports", 0.9, 0.05, 0.05)   # predicts supports (correct)
        bad = lambda i: row(i, "supports", 0.2, 0.75, 0.05)    # predicts refutes (wrong)
        rowsA = [good(1), good(2), bad(3), bad(4)]   # P=1.0, Q=0.0
        rowsB = [bad(1), bad(2), good(3), good(4)]   # P=0.0, Q=1.0
        dommap = [{"id": "r1", "domain": "P"}, {"id": "r2", "domain": "P"},
                  {"id": "r3", "domain": "Q"}, {"id": "r4", "domain": "Q"}]
        pa = _write_jsonl(rowsA); pb = _write_jsonl(rowsB); ma = _write_jsonl(dommap)
        res = dmb.build(pa, ma, mode="binary", probs2=pb, map2=ma, bottom_k=1)
        st = res["stability"]
        self.assertEqual(st["common_domains"], 2)
        self.assertEqual(st["lowest_A"], "Q")   # A: Q acc 0 lowest
        self.assertEqual(st["lowest_B"], "P")   # B: P acc 0 lowest
        self.assertAlmostEqual(st["spearman_rank"], -1.0, places=2)
        self.assertEqual(st["bottom_k_low_on_both"], [])  # lowest differs -> empty overlap at k=1
        for f in (pa, pb, ma):
            os.remove(f)

    def test_main_writes_out(self):
        rows = [row(1, "supports", 0.9, 0.05, 0.05)]
        pp = _write_jsonl(rows); mp = _write_jsonl([{"id": "r1", "domain": "A"}])
        fd, outp = tempfile.mkstemp(suffix=".json"); os.close(fd)
        rc = dmb.main(["--probs", pp, "--map", mp, "--mode", "binary", "--out", outp])
        self.assertEqual(rc, 0)
        with io.open(outp, encoding="utf-8") as f:
            saved = json.load(f)
        self.assertIn("per_domain", saved)
        os.remove(pp); os.remove(mp); os.remove(outp)


if __name__ == "__main__":
    unittest.main()
