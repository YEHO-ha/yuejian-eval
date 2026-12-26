# -*- coding: utf-8 -*-
"""Tests for tools/recipe_transfer.py (audit whether a service recipe transfers or must be refit)."""
import io
import json
import os
import tempfile
import unittest

import tools.recipe_transfer as rt


def _write(rows):
    fd, p = tempfile.mkstemp(suffix=".jsonl"); os.close(fd)
    with io.open(p, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return p


def calibrated_rows(n=120, acc=0.9):
    """Rows calibrated at T=1: confident & mostly correct, so borrowing a big T over-flattens."""
    order = ["supports", "refutes", "insufficient"]
    rows = []
    ncorrect = int(round(n * acc))
    for i in range(n):
        if i < ncorrect:
            # correct, confidence 0.9 on a labelled answer
            if i % 2 == 0:
                rows.append({"id": "c%d" % i, "gold": "supports", "order": order, "probs": [0.9, 0.1, 0.0]})
            else:
                rows.append({"id": "c%d" % i, "gold": "refutes", "order": order, "probs": [0.1, 0.9, 0.0]})
        else:
            # wrong, confidence 0.8 on the wrong label (pred supports but gold refutes)
            rows.append({"id": "w%d" % i, "gold": "refutes", "order": order, "probs": [0.8, 0.2, 0.0]})
    return rows


class RecipeTransferTest(unittest.TestCase):
    def test_transfer_ok_when_borrowing_same_temp(self):
        p = _write(calibrated_rows())
        try:
            res = rt.build(p, 1.0, None, mode="binary", folds=5, temp_gap=10.0)
        finally:
            os.remove(p)
        self.assertEqual(res["verdict"]["decision"], "transfer_ok")
        self.assertEqual(res["n"], 120)
        # at T=1 borrowed == baseline, so no harm
        self.assertAlmostEqual(res["borrowed"]["ece_at_borrowed"], res["target_baseline"]["ece_T1"], places=6)

    def test_refit_required_when_large_temp_harms(self):
        p = _write(calibrated_rows())
        try:
            res = rt.build(p, 3.0, None, mode="binary", folds=5)
        finally:
            os.remove(p)
        self.assertEqual(res["verdict"]["decision"], "refit_required")
        self.assertTrue(any("worsens" in r for r in res["verdict"]["reasons"]))

    def test_binary_mode_filters_non_supref_gold(self):
        rows = calibrated_rows()
        rows.append({"id": "ins1", "gold": "insufficient", "order": ["supports", "refutes", "insufficient"], "probs": [0.2, 0.2, 0.6]})
        p = _write(rows)
        try:
            res = rt.build(p, 1.0, None, mode="binary", temp_gap=10.0)
        finally:
            os.remove(p)
        self.assertEqual(res["n"], 120)  # insufficient-gold row dropped

    def test_gate_applied_when_gate_given(self):
        p = _write(calibrated_rows())
        try:
            res = rt.build(p, 1.0, (0.6, 0.0), mode="binary", temp_gap=10.0)
        finally:
            os.remove(p)
        self.assertIsNotNone(res["borrowed"]["gate_applied"])
        self.assertGreater(res["borrowed"]["gate_applied"]["coverage"], 0.0)

    def test_read_recipe_nested_and_flat(self):
        nested = {"temp": 1.95, "gate": {"gate": {"conf": 0.6, "margin": 0.0}}, "mode": "binary"}
        self.assertEqual(rt._read_recipe(nested), (1.95, (0.6, 0.0)))
        flat = {"temp": 1.5, "conf": 0.7, "margin": 0.1}
        self.assertEqual(rt._read_recipe(flat), (1.5, (0.7, 0.1)))

    def test_main_reads_recipe_and_writes_out(self):
        p = _write(calibrated_rows())
        recp = p + ".recipe.json"
        outp = p + ".out.json"
        with io.open(recp, "w", encoding="utf-8") as f:
            json.dump({"temp": 1.95, "gate": {"gate": {"conf": 0.6, "margin": 0.0}}, "mode": "binary"}, f)
        try:
            rc = rt.main(["--target", p, "--recipe", recp, "--out", outp, "--temp-gap", "10"])
            self.assertEqual(rc, 0)
            res = json.load(io.open(outp, encoding="utf-8"))
            self.assertEqual(res["borrowed"]["temp"], 1.95)
            self.assertEqual(res["borrowed"]["gate"]["conf"], 0.6)
        finally:
            for f in (p, recp, outp):
                if os.path.exists(f):
                    os.remove(f)

    def test_argmax_mode_keeps_all_labels(self):
        order = ["supports", "refutes", "insufficient"]
        rows = [{"id": "a", "gold": "insufficient", "order": order, "probs": [0.1, 0.1, 0.8]},
                {"id": "b", "gold": "supports", "order": order, "probs": [0.8, 0.1, 0.1]}]
        p = _write(rows)
        try:
            res = rt.build(p, 1.0, None, mode="argmax", temp_gap=10.0)
        finally:
            os.remove(p)
        self.assertEqual(res["n"], 2)


if __name__ == "__main__":
    unittest.main()
